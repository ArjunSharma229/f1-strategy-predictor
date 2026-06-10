"""Stage 1 — INGEST.

Pull race results, lap times and pit stops from the Jolpica F1 API.
Cache every raw response to disk so we never re-hit a volunteer-funded
API for data we already have. If a cache file exists, the network is
never touched.
"""
from __future__ import annotations
import json
import time
import logging
from pathlib import Path
import requests

from app.config import (
    JOLPICA_BASE, RAW_DIR, REQUEST_THROTTLE_S, REQUEST_TIMEOUT_S, PAGE_LIMIT,
)

log = logging.getLogger("etl.ingest")


def _cache_path(season: int, rnd: int, kind: str) -> Path:
    d = RAW_DIR / str(season)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{rnd:02d}_{kind}.json"


def _get(url: str) -> dict:
    """Single throttled GET with exponential backoff on 429. Caller handles caching."""
    time.sleep(REQUEST_THROTTLE_S)
    backoff = 5.0
    for attempt in range(6):
        resp = requests.get(url, timeout=REQUEST_TIMEOUT_S,
                            headers={"User-Agent": "f1-strategy-predictor/1.0"})
        if resp.status_code != 429:
            resp.raise_for_status()
            return resp.json()
        wait = float(resp.headers.get("Retry-After", backoff))
        log.warning("429 rate-limited; retrying in %.0fs (attempt %s/6)", wait, attempt + 1)
        time.sleep(wait)
        backoff = min(backoff * 2, 120)
    resp.raise_for_status()  # raise after exhausting retries


def _fetch_paginated(path: str) -> list[dict]:
    """Walk Jolpica's limit/offset pagination, return all MRData pages."""
    pages, offset = [], 0
    while True:
        url = f"{JOLPICA_BASE}/{path}?limit={PAGE_LIMIT}&offset={offset}"
        data = _get(url)
        pages.append(data)
        mr = data["MRData"]
        total = int(mr.get("total", 0))
        offset += PAGE_LIMIT
        if offset >= total:
            break
    return pages


def _cached_or_fetch(season: int, rnd: int, kind: str, path: str) -> list[dict]:
    cp = _cache_path(season, rnd, kind)
    if cp.exists():
        return json.loads(cp.read_text())
    log.info("fetch %s %s round %s", season, kind, rnd)
    pages = _fetch_paginated(path)
    cp.write_text(json.dumps(pages))
    return pages


def season_schedule(season: int) -> list[dict]:
    """[{round, circuitId}, ...] for a season, from the cached schedule."""
    pages = _cached_or_fetch(season, 0, "schedule", f"{season}")
    races = pages[0]["MRData"]["RaceTable"]["Races"]
    return [{"round": int(r["round"]),
             "circuit": r["Circuit"]["circuitId"]} for r in races]


def fetch_round(season: int, rnd: int) -> dict:
    """All three datasets for one race, from cache where possible."""
    return {
        "results": _cached_or_fetch(season, rnd, "results", f"{season}/{rnd}/results"),
        "laps":    _cached_or_fetch(season, rnd, "laps",    f"{season}/{rnd}/laps"),
        "pitstops":_cached_or_fetch(season, rnd, "pitstops",f"{season}/{rnd}/pitstops"),
    }


def fetch_season(season: int) -> list[dict]:
    """Every round of a season as raw bundles, each tagged with its circuit."""
    out = []
    for entry in season_schedule(season):
        rnd, circuit = entry["round"], entry["circuit"]
        try:
            bundle = fetch_round(season, rnd)
            bundle["season"], bundle["round"] = season, rnd
            bundle["circuit"] = circuit
            out.append(bundle)
        except requests.HTTPError as e:
            log.warning("skip %s round %s: %s", season, rnd, e)
    return out
