"""ETL orchestrator. Ingest -> clean (+gaps) -> features -> versioned parquet.

Writes data/features/v{n}/features.parquet. Each run that includes a new
season bumps the version, which is what makes a retrain meaningful.
"""
from __future__ import annotations
import logging
import polars as pl

from app.config import FEATURE_DIR, SEASONS
from app.etl import ingest, clean, features

log = logging.getLogger("etl.pipeline")


def _next_version() -> int:
    existing = [int(p.name[1:]) for p in FEATURE_DIR.glob("v*") if p.name[1:].isdigit()]
    return (max(existing) + 1) if existing else 1


def run_etl(seasons: list[int] | None = None) -> dict:
    seasons = seasons or SEASONS
    all_laps, all_pits = [], []

    for season in seasons:
        for bundle in ingest.fetch_season(season):
            lf = clean.laps_to_frame(bundle)
            pf = clean.pitstops_to_frame(bundle)
            if not lf.is_empty():
                all_laps.append(lf)
            if not pf.is_empty():
                all_pits.append(pf)

    if not all_laps:
        log.warning("no lap data ingested")
        return {"version": None, "rows": 0}

    laps = pl.concat(all_laps, how="vertical_relaxed")
    pits = pl.concat(all_pits, how="vertical_relaxed") if all_pits else pl.DataFrame()

    laps = clean.add_gaps(laps)          # gaps first: needs unbroken cum-time
    laps = clean.drop_neutralised_laps(laps)
    stints = features.build_stints(laps, pits)
    stints = features.attach_target(stints)
    table = features.finalize(stints)

    version = _next_version()
    out_dir = FEATURE_DIR / f"v{version}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "features.parquet"
    table.write_parquet(out_path)
    log.info("wrote %s rows to %s", table.height, out_path)
    return {"version": f"v{version}", "rows": table.height, "path": str(out_path),
            "seasons": seasons}


def latest_features_path():
    versions = sorted(
        [p for p in FEATURE_DIR.glob("v*") if (p / "features.parquet").exists()],
        key=lambda p: int(p.name[1:]),
    )
    return (versions[-1] / "features.parquet") if versions else None
