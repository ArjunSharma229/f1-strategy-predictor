/* Signature element: a lap-track strip showing the current lap, the optimal
   pit lap, and the +/- uncertainty band shaded around it. The band IS the
   insight — a confident call is a narrow band. */
import type { Prediction } from "../types";

export function PitWindowBar({
  p, currentLap, urgent,
}: { p: Prediction; currentLap: number; urgent: boolean }) {
  const span = 20; // laps of track shown ahead of the current lap
  const start = currentLap;
  const end = currentLap + span;
  const pct = (lap: number) => ((lap - start) / (end - start)) * 100;

  const optimal = Math.max(start, Math.min(end, p.optimal_pit_lap));
  const lo = Math.max(start, optimal - p.uncertainty_laps);
  const hi = Math.min(end, optimal + p.uncertainty_laps);

  return (
    <div className={`pitbar ${urgent ? "pitbar--urgent" : ""}`}>
      <div className="pitbar__track">
        {!p.window_passed && (
          <div
            className="pitbar__band"
            style={{ left: `${pct(lo)}%`, width: `${pct(hi) - pct(lo)}%` }}
          />
        )}
        <div className="pitbar__now" style={{ left: `0%` }}>
          <span className="pitbar__tick" />
          <span className="pitbar__lbl">L{currentLap}</span>
        </div>
        {!p.window_passed && (
          <div className="pitbar__opt" style={{ left: `${pct(optimal)}%` }}>
            <span className="pitbar__tick pitbar__tick--opt" />
            <span className="pitbar__lbl pitbar__lbl--opt">box L{p.optimal_pit_lap}</span>
          </div>
        )}
      </div>
      <div className="pitbar__scale">
        <span>now</span>
        <span>+{span} laps</span>
      </div>
    </div>
  );
}
