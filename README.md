# Pit Wall — F1 Pit-Stop Strategy Predictor

An end-to-end ML system that recommends the optimal pit-stop lap for a
Formula 1 driver and explains the call the way a race engineer would over
team radio.

Built to demonstrate an **AI-native engineering workflow**: a live data
pipeline, a model that retrains on a schedule, and a local LLM that turns
the model's numbers into human reasoning — all containerised behind one
`docker compose up`.

```
Jolpica API ─▶ ETL (Polars) ─▶ XGBoost regressor ─▶ FastAPI ─▶ React console
                   ▲                   ▲                │
                   └── APScheduler ────┘          Ollama (Llama 3.1 8B)
                       retrains on a              explains the call
                       schedule (MLflow-tracked)
```

**Read `PROJECT_GUIDE.md` for the full documentation** — dataset, algorithms,
every design decision with its alternatives, the path to hosting this online,
and likely interview questions.

---

## How to run

### Prerequisites
- Docker + Docker Compose (Docker Desktop is fine)
- ~6 GB free disk (the LLM weights) and ~8 GB RAM
- Nothing else — no API keys, no accounts

### Steps

```bash
# 1. Clone / unzip the project, then from the repo root:
cp .env.example .env          # optional — defaults work as-is

# 2. Bring up the whole stack (4 services):
docker compose up --build
```

**What happens on first boot (one-time, allow ~15 min total):**

1. `ollama` starts, and `ollama-pull` downloads Llama 3.1 8B (~5 GB) into a
   cached volume.
2. `backend` starts serving **immediately**; in the background it runs the
   first ETL — fetching 3 seasons of lap/pit data from the Jolpica API
   (politely throttled, ~10 min) — then trains the first model. Every API
   response is cached on the data volume, so this only ever happens once.
3. `frontend` comes up at once.

Watch progress: `docker compose logs -f backend` — you'll see the ETL fetch
lines, then `bootstrap complete`.

### Open it

| What | URL |
|---|---|
| Strategy console | http://localhost:5173 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health / readiness | http://localhost:8000/health |

`/health` shows `model_ready: false` until the first train lands; the UI
footer says "model warming up" until then.

### Try it
1. Click a preset chip (e.g. **Silverstone undercut threat**) → **Predict
   strategy**. You get the optimal pit lap, the ± window on the lap strip,
   the top model factors, and the race-engineer narrative from the LLM.
2. Drag **Tyre age** up to ~45 laps → predict again → the call flips to
   **BOX NOW** (window passed).

### Watch a live retrain
The scheduler releases the held-back 2025 season after `RETRAIN_INTERVAL_MIN`
(default 10 min) and retrains; the model version in the footer increments.
To force it immediately:

```bash
curl -X POST http://localhost:8000/retrain
```
…or click **Trigger retrain** in the UI.

### Run the tests
```bash
make test          # or: cd backend && DATA_ROOT=/tmp/f1 python -m pytest tests/ -q
```

### Useful commands
```bash
make logs      # tail backend logs (watch ETL + retrains)
make down      # stop everything
make fresh     # wipe data volume, rebuild from zero
```

### Troubleshooting
- **Narratives look templated** → the LLM model hasn't finished pulling yet
  (the API falls back to a deterministic explanation rather than hanging).
  Check `docker compose logs ollama-pull`.
- **Low-RAM machine** → set `OLLAMA_MODEL=llama3.2:3b` in `.env`. The LLM
  only writes the explanation; the strategy call itself comes from XGBoost.
- **`/model-info` returns 503** → first ETL still running; see
  `docker compose logs -f backend`.
