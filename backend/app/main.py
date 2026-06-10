"""FastAPI app — the strategy service.

Endpoints:
  POST /predict      scenario -> pit-lap recommendation + narrative
  POST /retrain      manually fire a retrain (the demo button)
  GET  /model-info   current model version + metrics
  GET  /scenarios    preset race situations for one-tap demoing
  GET  /health       liveness + Ollama/model readiness
"""
from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import Scenario, Prediction, ModelInfo
from app.ml import predict as predict_mod, registry
from app.llm import client as llm_client
from app.scheduler import jobs

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    jobs.bootstrap_async()   # non-blocking: API serves while first ETL runs
    jobs.start()
    yield


app = FastAPI(title="F1 Pit-Stop Strategy Predictor", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# Preset circuits use Ergast/Jolpica circuitIds (marina_bay = Singapore).
PRESETS = [
    {"name": "Silverstone undercut threat", "circuit": "silverstone", "driver": "VER",
     "current_lap": 28, "tyre_age": 24, "position": 3, "gap_ahead": 2.1, "gap_behind": 1.8},
    {"name": "Monaco track-position hold", "circuit": "monaco", "driver": "LEC",
     "current_lap": 40, "tyre_age": 30, "position": 1, "gap_ahead": 0.0, "gap_behind": 3.2},
    {"name": "Monza fresh tyres", "circuit": "monza", "driver": "HAM",
     "current_lap": 12, "tyre_age": 11, "position": 6, "gap_ahead": 1.2, "gap_behind": 0.9},
]


@app.get("/health")
def health():
    return {"status": "ok",
            "model_ready": registry.latest_dir() is not None,
            "ollama_ready": llm_client.health()}


@app.get("/scenarios")
def scenarios():
    return PRESETS


@app.get("/model-info", response_model=ModelInfo)
def model_info():
    _, meta = registry.load_latest()
    if meta is None:
        raise HTTPException(503, "No model trained yet — first ETL may still be running. Check /health.")
    return ModelInfo(
        version=meta["version"], trained_at=meta.get("trained_at"),
        mae_laps=meta.get("mae_laps"), rmse_laps=meta.get("rmse_laps"),
        n_train_rows=meta.get("n_train_rows"),
        seasons_seen=meta.get("seasons_seen", []),
    )


@app.post("/predict", response_model=Prediction)
def predict(scn: Scenario):
    try:
        result = predict_mod.predict(scn)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    narrative = llm_client.narrate(scn, result)
    result.pop("_feats", None)
    return Prediction(narrative=narrative, **result)


@app.post("/retrain")
def retrain():
    jobs.retrain_tick()
    _, meta = registry.load_latest()
    return {"status": "retrained", "model": meta}
