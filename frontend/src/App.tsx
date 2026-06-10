import { useEffect, useState } from "react";
import type { Scenario, Prediction, ModelInfo, Preset } from "./types";
import { api } from "./api";
import { ScenarioForm } from "./components/ScenarioForm";
import { RecommendationCard } from "./components/RecommendationCard";
import { ModelInfoBar } from "./components/ModelInfoBar";

const DEFAULT_SCN: Scenario = {
  circuit: "silverstone", driver: "VER", current_lap: 28,
  tyre_age: 24, position: 3, gap_ahead: 2.1, gap_behind: 1.8,
};

export default function App() {
  const [scn, setScn] = useState<Scenario>(DEFAULT_SCN);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [pred, setPred] = useState<Prediction | null>(null);
  const [info, setInfo] = useState<ModelInfo | null>(null);
  const [loading, setLoading] = useState(false);
  const [retraining, setRetraining] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadInfo = () => api.modelInfo().then(setInfo).catch(() => setInfo(null));

  useEffect(() => {
    api.scenarios().then(setPresets).catch(() => {});
    loadInfo();
    const t = setInterval(loadInfo, 15000); // catch background retrains
    return () => clearInterval(t);
  }, []);

  const onPredict = async () => {
    setLoading(true); setError(null);
    try {
      setPred(await api.predict(scn));
      loadInfo();
    } catch (e) {
      setError(e instanceof Error ? e.message : "prediction failed");
    } finally {
      setLoading(false);
    }
  };

  const onRetrain = async () => {
    setRetraining(true);
    try { await api.retrain(); await loadInfo(); }
    finally { setRetraining(false); }
  };

  return (
    <div className="app">
      <header className="masthead">
        <div className="masthead__mark">
          <span className="masthead__dot" />
          PIT WALL
        </div>
        <div className="masthead__sub">pit-stop strategy console</div>
      </header>

      <main className="grid">
        <ScenarioForm
          scn={scn} setScn={setScn} presets={presets}
          onPredict={onPredict} loading={loading}
        />
        <div className="output">
          {error && <div className="error">{error}</div>}
          {pred ? (
            <RecommendationCard p={pred} currentLap={scn.current_lap} />
          ) : (
            <div className="empty">
              Set the race situation and call for a strategy.
            </div>
          )}
        </div>
      </main>

      <ModelInfoBar info={info} onRetrain={onRetrain} retraining={retraining} />
    </div>
  );
}
