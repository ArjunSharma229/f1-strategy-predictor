import type { Prediction } from "../types";
import { PitWindowBar } from "./PitWindowBar";

export function RecommendationCard({ p, currentLap }: { p: Prediction; currentLap: number }) {
  const urgent = p.window_passed || p.laps_to_pit <= 2;
  const headline = p.window_passed
    ? "BOX NOW"
    : p.laps_to_pit <= 2
    ? "BOX THIS LAP"
    : `PIT LAP ${p.optimal_pit_lap}`;

  return (
    <section className={`reco ${urgent ? "reco--urgent" : ""}`}>
      <div className="reco__head">
        <div>
          <div className="reco__eyebrow">strategy call</div>
          <div className="reco__headline">{headline}</div>
        </div>
        <div className="reco__conf">
          <div className="reco__conf-num">{Math.round(p.confidence * 100)}%</div>
          <div className="reco__conf-lbl">confidence</div>
        </div>
      </div>

      <PitWindowBar p={p} currentLap={currentLap} urgent={urgent} />

      {!p.window_passed && (
        <div className="reco__meta">
          <span>{p.laps_to_pit} laps away</span>
          <span>·</span>
          <span>±{p.uncertainty_laps} laps</span>
          <span>·</span>
          <span>stint {p.predicted_stint_length} laps</span>
        </div>
      )}

      <div className="reco__factors">
        <div className="reco__factors-lbl">why</div>
        {p.top_factors.map((f) => (
          <div className="factor" key={f.label}>
            <span className="factor__name">{f.label}</span>
            <span className="factor__val">{f.value}</span>
            <span
              className={`factor__bar ${f.contribution >= 0 ? "pos" : "neg"}`}
              style={{ width: `${Math.min(100, Math.abs(f.contribution) * 40)}%` }}
            />
          </div>
        ))}
      </div>

      <div className="reco__radio">
        <div className="reco__radio-lbl">race engineer</div>
        <p className="reco__radio-text">{p.narrative}</p>
      </div>
    </section>
  );
}
