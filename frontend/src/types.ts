export interface Scenario {
  circuit: string;        // Ergast/Jolpica circuitId
  driver: string;
  current_lap: number;
  tyre_age: number;
  position: number;
  gap_ahead: number;
  gap_behind: number;
}

export interface Factor {
  label: string;
  value: string;
  contribution: number;
}

export interface Prediction {
  optimal_pit_lap: number;
  laps_to_pit: number;
  window_passed: boolean;
  predicted_stint_length: number;
  uncertainty_laps: number;
  confidence: number;
  top_factors: Factor[];
  narrative: string;
  model_version: string;
}

export interface ModelInfo {
  version: string;
  trained_at: string | null;
  mae_laps: number | null;
  rmse_laps: number | null;
  n_train_rows: number | null;
  seasons_seen: number[];
}

export interface Preset extends Scenario {
  name: string;
}
