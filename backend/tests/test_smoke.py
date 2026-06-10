"""Unit tests that run without network or a trained model."""
import polars as pl
from app.etl.clean import parse_laptime, add_gaps, GAP_CAP_S
from app.etl.features import build_stints, attach_target, finalize, FEATURE_COLS
from app.schemas import Scenario


def test_parse_laptime():
    assert abs(parse_laptime("1:32.456") - 92.456) < 1e-6
    assert abs(parse_laptime("58.123") - 58.123) < 1e-6
    assert parse_laptime("") is None
    assert parse_laptime("n/a") is None


def test_scenario_defaults():
    s = Scenario(circuit="monza", current_lap=12, tyre_age=11,
                 position=6, gap_ahead=1.2, gap_behind=0.9)
    assert s.driver == "VER"


def test_add_gaps_orders_and_caps():
    # Two drivers, two laps; driver a is ~2s/lap quicker.
    laps = pl.DataFrame({
        "season": [2024]*4, "round": [1]*4, "circuit": ["monza"]*4,
        "driver": ["a", "b", "a", "b"],
        "lap": [1, 1, 2, 2],
        "position": [1, 2, 1, 2],
        "laptime_s": [90.0, 92.0, 90.0, 92.0],
    })
    g = add_gaps(laps)
    lead = g.filter((pl.col("driver") == "a") & (pl.col("lap") == 2)).row(0, named=True)
    chase = g.filter((pl.col("driver") == "b") & (pl.col("lap") == 2)).row(0, named=True)
    assert lead["gap_ahead"] == GAP_CAP_S          # leader: clear air
    assert abs(lead["gap_behind"] - 4.0) < 1e-6    # 2s/lap * 2 laps
    assert abs(chase["gap_ahead"] - 4.0) < 1e-6
    assert chase["gap_behind"] == GAP_CAP_S        # last car


def _toy_laps(circuit="monza", season=2024, rnd=1, driver="a", n=12):
    return pl.DataFrame({
        "season": [season]*n, "round": [rnd]*n, "circuit": [circuit]*n,
        "driver": [driver]*n, "lap": list(range(1, n+1)),
        "position": [3]*n,
        "laptime_s": [90.0 + 0.1*i for i in range(n)],
        "gap_ahead": [2.0]*n, "gap_behind": [1.5]*n,
    })


def test_build_stints_splits_on_pit():
    laps = _toy_laps(n=12)
    pits = pl.DataFrame({"season": [2024], "round": [1], "driver": ["a"],
                         "stop": [1], "pit_lap": [6], "pit_duration_s": [22.0]})
    st = build_stints(laps, pits)
    assert st.height == 2                       # two stints around lap 6
    assert sorted(st["stint_length"].to_list()) == [6, 6]
    assert st["circuit"].unique().to_list() == ["monza"]


def test_attach_target_groups_by_circuit_not_round():
    # Same round number, DIFFERENT circuits -> must not pool together.
    a = _toy_laps(circuit="monza", season=2023, rnd=5)
    b = _toy_laps(circuit="monaco", season=2024, rnd=5)
    st = build_stints(pl.concat([a, b]), pl.DataFrame())
    st = attach_target(st)
    assert "optimal_stint_length" in st.columns
    assert st.filter(pl.col("optimal_stint_length").is_null()).height == 0


def test_finalize_uses_circuit_specific_context():
    laps = pl.concat([_toy_laps(circuit="monaco"), 
                      _toy_laps(circuit="monza", driver="b")])
    st = finalize(attach_target(build_stints(laps, pl.DataFrame())))
    pit_losses = dict(zip(st["circuit"].to_list(), st["pit_loss"].to_list()))
    assert pit_losses["monaco"] != pit_losses["monza"]   # no constant features
    assert all(c in st.columns for c in FEATURE_COLS)
