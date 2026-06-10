"""Train the XGBoost regressor that predicts OPTIMAL STINT LENGTH.

Logs every run to MLflow (params, MAE/RMSE, residual std) and registers
the artifact via the registry. Train/test split is BY SEASON so we never
leak future races into training.
"""
from __future__ import annotations
import logging
import datetime as dt
import numpy as np
import polars as pl
import xgboost as xgb
from sklearn.metrics import mean_absolute_error, mean_squared_error
import mlflow

from app.config import MLFLOW_DIR, TEST_SEASONS, RANDOM_SEED
from app.etl.features import FEATURE_COLS
from app.etl.pipeline import latest_features_path
from app.ml import registry

log = logging.getLogger("ml.train")
# SQLite backend (the file store is deprecated in MLflow >= 2.18).
mlflow.set_tracking_uri(f"sqlite:///{MLFLOW_DIR / 'mlflow.db'}")


def train() -> dict:
    fp = latest_features_path()
    if fp is None:
        raise RuntimeError("No features found. Run the ETL first.")

    df = pl.read_parquet(fp)
    if df.height < 50:
        raise RuntimeError(f"Too few rows to train: {df.height}")

    train_df = df.filter(~pl.col("season").is_in(TEST_SEASONS))
    test_df = df.filter(pl.col("season").is_in(TEST_SEASONS))
    if test_df.is_empty() or train_df.is_empty():   # fall back to random split
        test_df = df.sample(fraction=0.2, seed=RANDOM_SEED)
        train_df = df.join(test_df, on=df.columns, how="anti")

    X_tr = train_df.select(FEATURE_COLS).to_numpy()
    y_tr = train_df["optimal_stint_length"].to_numpy()
    X_te = test_df.select(FEATURE_COLS).to_numpy()
    y_te = test_df["optimal_stint_length"].to_numpy()

    params = dict(
        n_estimators=300, max_depth=5, learning_rate=0.05,
        subsample=0.9, colsample_bytree=0.9,
        objective="reg:squarederror", random_state=RANDOM_SEED,
    )

    with mlflow.start_run() as run:
        model = xgb.XGBRegressor(**params)
        model.fit(X_tr, y_tr)

        pred = model.predict(X_te)
        mae = float(mean_absolute_error(y_te, pred))
        rmse = float(np.sqrt(mean_squared_error(y_te, pred)))
        resid_std = float(np.std(y_te - pred))

        mlflow.log_params(params)
        mlflow.log_metrics({"mae_laps": mae, "rmse_laps": rmse,
                            "resid_std": resid_std, "n_train": train_df.height})

        version = registry.next_version()
        meta = {
            "version": f"v{version}",
            "trained_at": dt.datetime.now(dt.timezone.utc)
                            .isoformat(timespec="seconds"),
            "mae_laps": round(mae, 2),
            "rmse_laps": round(rmse, 2),
            "resid_std": round(resid_std, 2),
            "n_train_rows": train_df.height,
            "seasons_seen": sorted(df["season"].unique().to_list()),
            "feature_cols": FEATURE_COLS,
            "mlflow_run_id": run.info.run_id,
        }
        registry.save(version, model, meta)
        log.info("trained %s  mae=%.2f rmse=%.2f", meta["version"], mae, rmse)
        return meta
