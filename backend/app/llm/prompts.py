"""Build the race-engineer prompt from the model's numeric output.

The LLM EXPLAINS the call; it never makes the prediction. Keeping that
boundary sharp is what makes the system reliable — the numbers come from
the model, the words come from the LLM.
"""
from __future__ import annotations
from app.schemas import Scenario


SYSTEM = (
    "You are a Formula 1 race strategist talking to your driver over team "
    "radio. Be concise, concrete and calm. Two or three sentences. Use real "
    "strategy reasoning (tyre life, undercut/overcut, track position). Always "
    "name the single biggest risk of the call."
)


def build(scn: Scenario, pred: dict) -> str:
    feats = pred["_feats"]
    if pred["window_passed"]:
        timing = (
            f"The optimal pit window has already passed (model wanted a "
            f"{pred['predicted_stint_length']:.0f}-lap stint, tyres are "
            f"{scn.tyre_age} laps old). Advise boxing immediately."
        )
    else:
        timing = (
            f"Model recommends pitting on lap {pred['optimal_pit_lap']} "
            f"({pred['laps_to_pit']} laps from now), confidence "
            f"{pred['confidence']:.0%}, +/- {pred['uncertainty_laps']:.0f} laps."
        )

    factors = "; ".join(f"{f['label']} {f['value']}" for f in pred["top_factors"])

    return (
        f"{SYSTEM}\n\n"
        f"Situation: {scn.driver} at {scn.circuit.replace('_', ' ').title()}, "
        f"lap {scn.current_lap}, running P{scn.position}. Tyre age "
        f"{scn.tyre_age} laps. Gap ahead {scn.gap_ahead:.1f}s, gap behind "
        f"{scn.gap_behind:.1f}s. Degradation {feats['deg_slope']:+.2f}s/lap.\n"
        f"{timing}\n"
        f"Key model factors: {factors}.\n\n"
        f"Give the radio call now."
    )


def fallback(scn: Scenario, pred: dict) -> str:
    """Deterministic explanation used when Ollama is slow/unavailable, so the
    demo never hangs and never shows an empty narrative."""
    if pred["window_passed"]:
        head = "Box this lap — we're past the optimal window."
    else:
        head = (f"Plan to box on lap {pred['optimal_pit_lap']}, "
                f"{pred['laps_to_pit']} laps away.")
    risk = ("undercut threat from behind" if scn.gap_behind < 2.5
            else "losing track position in traffic on exit")
    return (f"{head} Tyres are {scn.tyre_age} laps old and degradation is "
            f"the main driver. Watch the {risk}.")
