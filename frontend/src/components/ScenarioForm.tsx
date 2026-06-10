import type { Scenario, Preset } from "../types";

// value = Ergast/Jolpica circuitId (what the backend trains on),
// label = what a human calls the track.
const CIRCUITS: { id: string; label: string }[] = [
  { id: "silverstone", label: "Silverstone" },
  { id: "monaco", label: "Monaco" },
  { id: "monza", label: "Monza" },
  { id: "spa", label: "Spa-Francorchamps" },
  { id: "marina_bay", label: "Singapore" },
  { id: "hungaroring", label: "Hungaroring" },
  { id: "bahrain", label: "Bahrain" },
  { id: "jeddah", label: "Jeddah" },
  { id: "suzuka", label: "Suzuka" },
  { id: "interlagos", label: "Interlagos" },
];

function Slider(props: {
  label: string; value: number; min: number; max: number; step?: number;
  unit?: string; onChange: (v: number) => void;
}) {
  return (
    <label className="field">
      <span className="field__lbl">
        {props.label}
        <b>{props.value}{props.unit ?? ""}</b>
      </span>
      <input
        type="range" min={props.min} max={props.max} step={props.step ?? 1}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
      />
    </label>
  );
}

export function ScenarioForm({
  scn, setScn, presets, onPredict, loading,
}: {
  scn: Scenario;
  setScn: (s: Scenario) => void;
  presets: Preset[];
  onPredict: () => void;
  loading: boolean;
}) {
  const set = (patch: Partial<Scenario>) => setScn({ ...scn, ...patch });

  return (
    <section className="form">
      <div className="form__presets">
        {presets.map((p) => (
          <button key={p.name} className="chip" onClick={() => {
            const { name, ...rest } = p; void name; setScn(rest);
          }}>
            {p.name}
          </button>
        ))}
      </div>

      <div className="form__row">
        <label className="field">
          <span className="field__lbl">Circuit</span>
          <select value={scn.circuit} onChange={(e) => set({ circuit: e.target.value })}>
            {CIRCUITS.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </select>
        </label>
        <label className="field">
          <span className="field__lbl">Driver</span>
          <input value={scn.driver} maxLength={3}
            onChange={(e) => set({ driver: e.target.value.toUpperCase() })} />
        </label>
      </div>

      <Slider label="Current lap" value={scn.current_lap} min={1} max={70}
        onChange={(v) => set({ current_lap: v })} />
      <Slider label="Tyre age" value={scn.tyre_age} min={0} max={60} unit=" laps"
        onChange={(v) => set({ tyre_age: v })} />
      <Slider label="Position" value={scn.position} min={1} max={20}
        onChange={(v) => set({ position: v })} />
      <Slider label="Gap ahead" value={scn.gap_ahead} min={0} max={30} step={0.1}
        unit="s" onChange={(v) => set({ gap_ahead: v })} />
      <Slider label="Gap behind" value={scn.gap_behind} min={0} max={30} step={0.1}
        unit="s" onChange={(v) => set({ gap_behind: v })} />

      <button className="predict" onClick={onPredict} disabled={loading}>
        {loading ? "Computing…" : "Predict strategy"}
      </button>
    </section>
  );
}
