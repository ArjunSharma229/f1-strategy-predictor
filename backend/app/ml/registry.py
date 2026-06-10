"""Tiny model registry over the shared volume.

Each trained model is a versioned folder holding the XGBoost JSON plus a
metadata sidecar. The 'latest' pointer is just the highest version number.
"""
from __future__ import annotations
import json
from pathlib import Path
from app.config import MODEL_DIR


def next_version() -> int:
    existing = [int(p.name[1:]) for p in MODEL_DIR.glob("v*") if p.name[1:].isdigit()]
    return (max(existing) + 1) if existing else 1


def save(version: int, model, meta: dict) -> Path:
    d = MODEL_DIR / f"v{version}"
    d.mkdir(parents=True, exist_ok=True)
    model.save_model(d / "model.json")
    (d / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
    return d


def latest_dir() -> Path | None:
    versions = sorted(
        [p for p in MODEL_DIR.glob("v*") if (p / "model.json").exists()],
        key=lambda p: int(p.name[1:]),
    )
    return versions[-1] if versions else None


def load_latest():
    import xgboost as xgb
    d = latest_dir()
    if d is None:
        return None, None
    model = xgb.XGBRegressor()
    model.load_model(d / "model.json")
    meta = json.loads((d / "meta.json").read_text())
    return model, meta
