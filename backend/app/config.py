"""Central configuration. All paths and tunables live here."""
from pathlib import Path
import os

# ── Paths (shared Docker volume mounts to /data) ──────────────────
DATA_ROOT = Path(os.getenv("DATA_ROOT", "/data"))
RAW_DIR = DATA_ROOT / "raw"            # cached Jolpica JSON
FEATURE_DIR = DATA_ROOT / "features"   # versioned features.parquet
MODEL_DIR = DATA_ROOT / "models"       # versioned model artifacts
MLFLOW_DIR = DATA_ROOT / "mlruns"      # MLflow tracking store (SQLite)

for _p in (RAW_DIR, FEATURE_DIR, MODEL_DIR, MLFLOW_DIR):
    _p.mkdir(parents=True, exist_ok=True)

# ── Jolpica API ───────────────────────────────────────────────────
JOLPICA_BASE = os.getenv("JOLPICA_BASE", "https://api.jolpi.ca/ergast/f1")
# Volunteer-funded API: be polite. Throttle + cache aggressively.
REQUEST_THROTTLE_S = float(os.getenv("REQUEST_THROTTLE_S", "0.6"))
REQUEST_TIMEOUT_S = float(os.getenv("REQUEST_TIMEOUT_S", "20"))
PAGE_LIMIT = 100  # Jolpica max page size

# Seasons to train on initially. Three seasons keeps the first-boot ETL
# to roughly ten minutes (every response is cached, so it only hurts once).
SEASONS = [int(s) for s in os.getenv("SEASONS", "2022,2023,2024").split(",")]
# Held-back seasons released by the scheduler to demo a live retrain.
HOLDOUT_SEASONS = [int(s) for s in os.getenv("HOLDOUT_SEASONS", "2025").split(",") if s]

# ── ML ────────────────────────────────────────────────────────────
TEST_SEASONS = [int(s) for s in os.getenv("TEST_SEASONS", "2024").split(",")]
RANDOM_SEED = 42

# ── LLM (Ollama) ──────────────────────────────────────────────────
OLLAMA_BASE = os.getenv("OLLAMA_BASE", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_TIMEOUT_S = float(os.getenv("OLLAMA_TIMEOUT_S", "12"))

# ── Scheduler ─────────────────────────────────────────────────────
# Short interval for the demo so a retrain is visible. Prod: weekly.
RETRAIN_INTERVAL_MIN = int(os.getenv("RETRAIN_INTERVAL_MIN", "10"))
