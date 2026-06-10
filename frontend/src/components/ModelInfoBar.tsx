import type { ModelInfo } from "../types";

export function ModelInfoBar({
  info, onRetrain, retraining,
}: { info: ModelInfo | null; onRetrain: () => void; retraining: boolean }) {
  return (
    <footer className="modelbar">
      <div className="modelbar__stats">
        {info ? (
          <>
            <span className="modelbar__ver">{info.version}</span>
            <span>MAE {info.mae_laps ?? "—"} laps</span>
            <span>RMSE {info.rmse_laps ?? "—"}</span>
            <span>{info.n_train_rows ?? "—"} rows</span>
            <span className="modelbar__seasons">
              {info.seasons_seen.join(" · ")}
            </span>
          </>
        ) : (
          <span>model warming up — first ETL can take ~10 min…</span>
        )}
      </div>
      <button className="retrain" onClick={onRetrain} disabled={retraining}>
        {retraining ? "Retraining…" : "Trigger retrain"}
      </button>
    </footer>
  );
}
