"""Stage 3 — FEATURE ENGINEERING.

Turn per-lap rows into per-stint training examples.

A *stint* is the run of laps between two pit stops (or race start/end).
For each stint we measure how the tyre degraded (lap-time slope), the gaps
to rivals when the stint began, and the circuit context — then attach the
TARGET: the stint length that, for similar situations at this circuit,
tended to produce the best finishing outcome.

Target framing (regression): predict OPTIMAL STINT LENGTH (laps); the API
converts that into an absolute pit lap at inference time.
"""
from __future__ import annotations
import numpy as np
import polars as pl

# Rough pit-loss seconds per circuit (time lost entering/exiting the pits)
# and an overtaking-difficulty index (0 easy .. 1 nearly impossible).
# Keys are Ergast/Jolpica circuitIds. A real system would derive these from
# the data itself; documented stand-ins keep the scaffold honest and small.
CIRCUIT_PIT_LOSS = {
    "monaco": 19.0, "marina_bay": 27.0, "silverstone": 20.0, "monza": 22.0,
    "spa": 19.0, "hungaroring": 19.5, "bahrain": 23.0, "jeddah": 19.0,
    "albert_park": 21.0, "suzuka": 22.0, "americas": 21.5, "interlagos": 20.0,
    "red_bull_ring": 19.0, "zandvoort": 20.5, "baku": 19.5, "miami": 21.0,
    "vegas": 20.0, "losail": 24.0, "yas_marina": 21.5, "shanghai": 22.5,
    "imola": 25.0, "catalunya": 21.5, "villeneuve": 18.5, "rodriguez": 22.0,
}
DEFAULT_PIT_LOSS = 21.0

CIRCUIT_OVERTAKE_DIFFICULTY = {
    "monaco": 0.98, "marina_bay": 0.85, "hungaroring": 0.80, "spa": 0.30,
    "monza": 0.25, "silverstone": 0.45, "bahrain": 0.35, "jeddah": 0.40,
    "albert_park": 0.60, "suzuka": 0.65, "americas": 0.40, "interlagos": 0.35,
    "red_bull_ring": 0.35, "zandvoort": 0.75, "baku": 0.45, "miami": 0.50,
    "vegas": 0.35, "losail": 0.55, "yas_marina": 0.55, "shanghai": 0.45,
    "imola": 0.80, "catalunya": 0.60, "villeneuve": 0.45, "rodriguez": 0.50,
}
DEFAULT_OVERTAKE = 0.55

FEATURE_COLS = [
    "start_lap", "start_position", "deg_slope",
    "gap_ahead", "gap_behind",
    "pit_loss", "overtake_difficulty",
]


def _stint_slope(laptimes: list[float]) -> float:
    """Linear deg slope (sec/lap) over a stint. Robust to short stints."""
    y = np.array([t for t in laptimes if t is not None], dtype=float)
    if len(y) < 4:
        return 0.0
    # Trim out-laps/in-laps (first & last) which are anomalous.
    y = y[1:-1] if len(y) > 5 else y
    x = np.arange(len(y))
    return float(np.polyfit(x, y, 1)[0])


def build_stints(laps: pl.DataFrame, pits: pl.DataFrame) -> pl.DataFrame:
    """Assemble per-driver-per-race stints with features and outcome columns.
    Uses partition_by (single pass) instead of repeated filters."""
    if laps.is_empty():
        return pl.DataFrame()

    pit_index: dict[tuple, list[int]] = {}
    if not pits.is_empty():
        for key, grp in pits.partition_by(
                ["season", "round", "driver"], as_dict=True).items():
            pit_index[key] = sorted(grp["pit_lap"].to_list())

    examples = []
    for key, dl in laps.partition_by(
            ["season", "round", "driver"], as_dict=True).items():
        season, rnd, driver = key
        dl = dl.sort("lap")
        if dl.height < 6:
            continue

        circuit = dl["circuit"][0]
        pit_laps = pit_index.get(key, [])
        boundaries = [int(dl["lap"].min()) - 1] + pit_laps + [int(dl["lap"].max())]
        final_pos = dl["position"].to_list()[-1]

        for i in range(len(boundaries) - 1):
            start_lap = boundaries[i] + 1
            end_lap = boundaries[i + 1]
            stint = dl.filter(
                (pl.col("lap") >= start_lap) & (pl.col("lap") <= end_lap))
            if stint.height < 4:
                continue
            first = stint.row(0, named=True)
            examples.append({
                "season": season, "round": rnd, "driver": driver,
                "circuit": circuit,
                "stint_index": i,
                "start_lap": start_lap,
                "start_position": first["position"],
                "gap_ahead": first.get("gap_ahead", 30.0),
                "gap_behind": first.get("gap_behind", 30.0),
                "deg_slope": _stint_slope(stint["laptime_s"].to_list()),
                "stint_length": stint.height,
                "final_position": final_pos,
                "positions_gained": first["position"] - final_pos,
            })

    return pl.DataFrame(examples) if examples else pl.DataFrame()


def attach_target(stints: pl.DataFrame) -> pl.DataFrame:
    """Label each stint with an OPTIMAL stint length.

    We can't observe counterfactuals, so we learn from what worked: within
    each (CIRCUIT, start-position band) — circuit, not round, so e.g. Monza
    2022 and Monza 2024 pool together while different tracks never mix —
    take the median stint length of drivers who gained or held position."""
    if stints.is_empty():
        return stints

    stints = stints.with_columns(
        (pl.col("start_position") // 5).alias("pos_band")
    )
    good = stints.filter(pl.col("positions_gained") >= 0)
    opt = (
        good.group_by(["circuit", "pos_band"])
        .agg(pl.col("stint_length").median().alias("optimal_stint_length"))
    )
    stints = stints.join(opt, on=["circuit", "pos_band"], how="left")
    gmed = float(stints["stint_length"].median())
    return stints.with_columns(
        pl.col("optimal_stint_length").fill_null(gmed)
    )


def finalize(stints: pl.DataFrame) -> pl.DataFrame:
    """Map circuit -> context features and select model columns + target.
    Crucially these are the SAME per-circuit values used at inference time,
    so there is no train/serve skew."""
    if stints.is_empty():
        return stints
    stints = stints.with_columns([
        pl.col("circuit").replace_strict(
            CIRCUIT_PIT_LOSS, default=DEFAULT_PIT_LOSS).alias("pit_loss"),
        pl.col("circuit").replace_strict(
            CIRCUIT_OVERTAKE_DIFFICULTY, default=DEFAULT_OVERTAKE
        ).alias("overtake_difficulty"),
    ])
    return stints.select(
        ["season", "round", "circuit", "driver"]
        + FEATURE_COLS + ["optimal_stint_length"]
    )
