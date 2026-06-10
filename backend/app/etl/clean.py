"""Stage 2 — CLEAN.

Flatten the nested Jolpica JSON into tidy per-lap and per-stop rows,
parse lap-time strings into seconds, derive live gaps to the cars ahead
and behind from cumulative race time, and drop laps run under safety car
or other neutralisations (their times are meaningless for degradation).

Order matters: gaps are computed from cumulative time BEFORE neutralised
laps are dropped, otherwise the cumulative clock would have holes.
"""
from __future__ import annotations
import logging
import polars as pl

log = logging.getLogger("etl.clean")

GAP_CAP_S = 30.0  # gaps beyond this are strategically equivalent to "clear air"


def parse_laptime(s: str) -> float | None:
    """'1:32.456' -> 92.456 ; '58.123' -> 58.123 ; junk -> None."""
    if not s:
        return None
    try:
        if ":" in s:
            m, rest = s.split(":", 1)
            return int(m) * 60 + float(rest)
        return float(s)
    except (ValueError, AttributeError):
        return None


def laps_to_frame(bundle: dict) -> pl.DataFrame:
    """Explode the laps JSON into one row per driver per lap."""
    rows = []
    for page in bundle["laps"]:
        for race in page["MRData"]["RaceTable"]["Races"]:
            for lap in race.get("Laps", []):
                lap_no = int(lap["number"])
                for t in lap["Timings"]:
                    rows.append({
                        "season": bundle["season"],
                        "round": bundle["round"],
                        "circuit": bundle["circuit"],
                        "driver": t["driverId"],
                        "lap": lap_no,
                        "position": int(t["position"]),
                        "laptime_s": parse_laptime(t.get("time", "")),
                    })
    return pl.DataFrame(rows) if rows else pl.DataFrame()


def pitstops_to_frame(bundle: dict) -> pl.DataFrame:
    rows = []
    for page in bundle["pitstops"]:
        for race in page["MRData"]["RaceTable"]["Races"]:
            for ps in race.get("PitStops", []):
                rows.append({
                    "season": bundle["season"],
                    "round": bundle["round"],
                    "driver": ps["driverId"],
                    "stop": int(ps["stop"]),
                    "pit_lap": int(ps["lap"]),
                    "pit_duration_s": parse_laptime(ps.get("duration", "")),
                })
    return pl.DataFrame(rows) if rows else pl.DataFrame()


def add_gaps(laps: pl.DataFrame) -> pl.DataFrame:
    """Gap to the car ahead/behind at every lap, from cumulative race time.

    Known simplification: for lapped cars the cumulative delta includes whole
    laps, so gaps are capped at GAP_CAP_S — beyond that the strategic meaning
    ('clear air') is the same anyway."""
    if laps.is_empty():
        return laps
    laps = laps.sort(["season", "round", "driver", "lap"]).with_columns(
        pl.col("laptime_s").fill_null(strategy="forward")
          .over(["season", "round", "driver"]).alias("_lt")
    ).with_columns(
        pl.col("_lt").cum_sum().over(["season", "round", "driver"]).alias("_cum")
    )
    laps = laps.sort(["season", "round", "lap", "position"]).with_columns([
        (pl.col("_cum") - pl.col("_cum").shift(1).over(["season", "round", "lap"]))
            .alias("gap_ahead"),
        (pl.col("_cum").shift(-1).over(["season", "round", "lap"]) - pl.col("_cum"))
            .alias("gap_behind"),
    ])
    return laps.with_columns([
        pl.col("gap_ahead").fill_null(GAP_CAP_S).clip(0, GAP_CAP_S),
        pl.col("gap_behind").fill_null(GAP_CAP_S).clip(0, GAP_CAP_S),
    ]).drop(["_lt", "_cum"])


def drop_neutralised_laps(laps: pl.DataFrame) -> pl.DataFrame:
    """Heuristic: a lap is 'neutralised' (SC/VSC/red flag) if the field's
    median time for that lap is far above the race's rolling baseline.
    Those laps are dropped so they don't corrupt degradation slopes."""
    if laps.is_empty():
        return laps
    field_median = (
        laps.group_by(["season", "round", "lap"])
            .agg(pl.col("laptime_s").median().alias("field_median"))
    )
    # Per-race baseline = 30th percentile of field medians (green-flag pace).
    baseline = (
        field_median.group_by(["season", "round"])
        .agg(pl.col("field_median").quantile(0.30).alias("baseline"))
    )
    j = field_median.join(baseline, on=["season", "round"])
    j = j.with_columns(
        (pl.col("field_median") > 1.25 * pl.col("baseline")).alias("neutralised")
    )
    laps = laps.join(
        j.select(["season", "round", "lap", "neutralised"]),
        on=["season", "round", "lap"], how="left",
    )
    return laps.filter(~pl.col("neutralised").fill_null(False)).drop("neutralised")
