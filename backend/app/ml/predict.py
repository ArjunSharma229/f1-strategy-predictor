"""Inference: scenario -> optimal pit lap + signed feature contributions.

The model predicts optimal STINT LENGTH. We convert that to an absolute
pit lap using the driver's current lap and tyre age, and surface the
top feature contributions (used by the LLM layer to explain the call).

The feature vector here is built with the SAME per-circuit tables the ETL
uses for training — that symmetry is what prevents train/serve skew.
"""
from __future__ import annotations
import numpy as np

from app.etl.clean import GAP_CAP_S
from app.etl.features import (
    FEATURE_COLS, CIRCUIT_PIT_LOSS, DEFAULT_PIT_LOSS,
    CIRCUIT_OVERTAKE_DIFFICULTY, DEFAULT_OVERTAKE,
)
from app.ml import registry
from app.schemas import Scenario, Factor


_HUMAN = {
    "start_lap": "Race lap",
    "start_position": "Track position",
    "deg_slope": "Tyre degradation",
    "gap_ahead": "Gap ahead",
    "gap_behind": "Undercut threat",
    "pit_loss": "Pit-lane time loss",
    "overtake_difficulty": "Overtaking difficulty",
}


def _estimate_deg_slope(scn: Scenario) -> float:
    """If the user didn't measure it, infer a plausible slope from tyre age:
    older tyres fall off faster (gentle convex curve)."""
    if scn.deg_slope is not None:
        return scn.deg_slope
    return round(0.004 * (scn.tyre_age ** 1.3), 3)


def _vector(scn: Scenario) -> tuple[np.ndarray, dict]:
    feats = {
        "start_lap": scn.current_lap - scn.tyre_age + 1,  # lap the stint began
        "start_position": scn.position,
        "deg_slope": _estimate_deg_slope(scn),
        "gap_ahead": min(scn.gap_ahead, GAP_CAP_S),
        "gap_behind": min(scn.gap_behind, GAP_CAP_S),
        "pit_loss": CIRCUIT_PIT_LOSS.get(scn.circuit.lower(), DEFAULT_PIT_LOSS),
        "overtake_difficulty": CIRCUIT_OVERTAKE_DIFFICULTY.get(
            scn.circuit.lower(), DEFAULT_OVERTAKE),
    }
    x = np.array([[feats[c] for c in FEATURE_COLS]], dtype=float)
    return x, feats


def _contributions(model, x: np.ndarray) -> dict[str, float]:
    """Per-feature SHAP-style contributions via XGBoost's pred_contribs."""
    import xgboost as xgb
    booster = model.get_booster()
    dm = xgb.DMatrix(x, feature_names=FEATURE_COLS)
    contribs = booster.predict(dm, pred_contribs=True)[0]  # last entry = bias
    return {FEATURE_COLS[i]: float(contribs[i]) for i in range(len(FEATURE_COLS))}


def predict(scn: Scenario) -> dict:
    model, meta = registry.load_latest()
    if model is None:
        raise RuntimeError("No trained model available yet.")

    x, feats = _vector(scn)
    pred_len = float(model.predict(x)[0])
    resid_std = float(meta.get("resid_std", 2.5))

    # Convert stint length -> absolute pit lap.
    laps_remaining_on_tyre = pred_len - scn.tyre_age
    optimal_pit_lap = max(1, int(round(scn.current_lap + laps_remaining_on_tyre)))
    laps_to_pit = optimal_pit_lap - scn.current_lap
    window_passed = laps_to_pit <= 0

    # Confidence shrinks as residual uncertainty grows (~2 lap band = good).
    confidence = float(max(0.05, min(0.97, 1.0 - (resid_std / 10.0))))

    contribs = _contributions(model, x)
    ranked = sorted(contribs.items(), key=lambda kv: abs(kv[1]), reverse=True)[:3]
    factors = [
        Factor(
            label=_HUMAN.get(k, k),
            value=_fmt_value(k, feats[k], scn),
            contribution=round(v, 3),
        ).model_dump()
        for k, v in ranked
    ]

    return {
        "optimal_pit_lap": optimal_pit_lap,
        "laps_to_pit": laps_to_pit,
        "window_passed": window_passed,
        "predicted_stint_length": round(pred_len, 1),
        "uncertainty_laps": round(resid_std, 1),
        "confidence": round(confidence, 2),
        "top_factors": factors,
        "model_version": meta.get("version", "unknown"),
        "_feats": feats,  # internal, for the prompt builder
    }


def _fmt_value(key: str, val, scn: Scenario) -> str:
    if key == "deg_slope":
        return f"{val:+.2f}s/lap"
    if key == "start_position":
        return f"P{scn.position}"
    if key in ("gap_ahead", "gap_behind"):
        return f"{val:.1f}s"
    if key == "pit_loss":
        return f"{val:.0f}s"
    if key == "overtake_difficulty":
        return f"{val:.2f}"
    if key == "start_lap":
        return f"tyre age {scn.tyre_age} laps"
    return str(val)
