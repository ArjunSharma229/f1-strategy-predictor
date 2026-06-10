"""APScheduler retraining loop + non-blocking first-time bootstrap.

A threading.Lock guarantees the bootstrap and a scheduler tick can never
run ETL/training concurrently. The API starts serving immediately; /health
reports model_ready=false until the first model lands.

On each tick the loop releases one held-back season (if any remain),
re-runs the ETL so a new feature version appears, and retrains — which is
what lets an interviewer watch the model version increment live.
"""
from __future__ import annotations
import logging
import threading
from apscheduler.schedulers.background import BackgroundScheduler

from app.config import SEASONS, HOLDOUT_SEASONS, RETRAIN_INTERVAL_MIN
from app.etl.pipeline import run_etl, latest_features_path
from app.ml.train import train
from app.ml import registry

log = logging.getLogger("scheduler")

_lock = threading.Lock()
# Seasons not yet "arrived". Popped one per tick to simulate fresh races.
_pending = list(HOLDOUT_SEASONS)
_active = list(SEASONS)
_scheduler: BackgroundScheduler | None = None


def _etl_and_train(seasons: list[int]) -> dict | None:
    with _lock:
        run_etl(seasons)
        return train()


def retrain_tick():
    global _pending, _active
    if _pending:
        season = _pending.pop(0)
        _active.append(season)
        log.info("new race data arrived: season %s", season)
    log.info("retraining on seasons %s", _active)
    try:
        meta = _etl_and_train(_active)
        log.info("retrain complete -> %s", meta["version"])
    except Exception as e:                       # never kill the scheduler
        log.exception("retrain failed: %s", e)


def bootstrap_async():
    """First boot: build features + train once, in the background, so the
    API is reachable immediately while the (long) first ETL runs."""
    if registry.latest_dir() is not None:
        return

    def _run():
        log.info("bootstrap: no model on disk; running first ETL + train "
                 "(first run fetches from Jolpica — allow several minutes)")
        try:
            if latest_features_path() is None:
                _etl_and_train(_active)
            else:
                with _lock:
                    train()
            log.info("bootstrap complete")
        except Exception as e:
            log.exception("bootstrap failed: %s", e)

    threading.Thread(target=_run, daemon=True, name="bootstrap").start()


def start():
    global _scheduler
    if _scheduler:
        return _scheduler
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(retrain_tick, "interval",
                       minutes=RETRAIN_INTERVAL_MIN, id="retrain")
    _scheduler.start()
    log.info("scheduler started: retrain every %s min", RETRAIN_INTERVAL_MIN)
    return _scheduler
