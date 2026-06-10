import type { Scenario, Prediction, ModelInfo, Preset } from "./types";

const BASE = "/api";

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json() as Promise<T>;
}

export const api = {
  predict: (s: Scenario) =>
    fetch(`${BASE}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(s),
    }).then(j<Prediction>),

  modelInfo: () => fetch(`${BASE}/model-info`).then(j<ModelInfo>),

  scenarios: () => fetch(`${BASE}/scenarios`).then(j<Preset[]>),

  retrain: () => fetch(`${BASE}/retrain`, { method: "POST" }).then(j<unknown>),
};
