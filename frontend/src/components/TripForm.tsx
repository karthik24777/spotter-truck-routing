import type { FormEvent } from "react";
import { CalendarClock, Loader2, Route, Scale } from "lucide-react";
import type { IntervalMiles } from "../types";
import { LocationAutocomplete } from "./LocationAutocomplete";

interface Props {
  origin: string;
  destination: string;
  departureLocal: string;
  loadWeightLbs: number;
  intervalMiles: IntervalMiles;
  loading: boolean;
  onOriginChange: (val: string, coords?: { lat: number; lon: number }) => void;
  onDestinationChange: (val: string, coords?: { lat: number; lon: number }) => void;
  onDepartureChange: (val: string) => void;
  onWeightChange: (val: number) => void;
  onIntervalChange: (val: IntervalMiles) => void;
  onSubmit: (e: FormEvent) => void;
}

const WEIGHT_PRESETS = [
  { label: "15k", value: 15000 },
  { label: "32k", value: 32000 },
  { label: "42k", value: 42000 },
  { label: "65k", value: 65000 },
];

const INTERVAL_OPTIONS: IntervalMiles[] = [10, 25, 50];

export function TripForm({
  origin,
  destination,
  departureLocal,
  loadWeightLbs,
  intervalMiles,
  loading,
  onOriginChange,
  onDestinationChange,
  onDepartureChange,
  onWeightChange,
  onIntervalChange,
  onSubmit,
}: Props) {
  return (
    <form
      onSubmit={onSubmit}
      className="space-y-3 rounded-xl border border-slate-800/90 bg-[#0b1b24]/95 p-3.5 shadow-lg"
    >
      <LocationAutocomplete
        label="Origin"
        placeholder="City, state, or lat, lon"
        value={origin}
        onChange={onOriginChange}
        accentColor="#22c55e"
      />

      <LocationAutocomplete
        label="Destination"
        placeholder="City, state, or lat, lon"
        value={destination}
        onChange={onDestinationChange}
        accentColor="#38bdf8"
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            <CalendarClock className="h-3.5 w-3.5 text-cyan-400" />
            Departure
          </label>
          <input
            type="datetime-local"
            value={departureLocal}
            onChange={(e) => onDepartureChange(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-700/80 bg-[#07131a] px-2.5 py-2 text-xs text-slate-100 outline-none transition focus:border-cyan-400/70"
          />
        </div>

        <div>
          <label className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            <Scale className="h-3.5 w-3.5 text-cyan-400" />
            Load Weight (lb)
          </label>
          <input
            type="number"
            min={0}
            max={200000}
            step={500}
            value={loadWeightLbs}
            onChange={(e) => onWeightChange(Math.max(0, Number(e.target.value) || 0))}
            required
            className="w-full rounded-lg border border-slate-700/80 bg-[#07131a] px-2.5 py-2 text-xs text-slate-100 outline-none transition focus:border-cyan-400/70"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1">
          <span className="mr-1 text-[11px] text-slate-400">Quick lb:</span>
          {WEIGHT_PRESETS.map((preset) => (
            <button
              key={preset.value}
              type="button"
              onClick={() => onWeightChange(preset.value)}
              className={`rounded-md px-2 py-0.5 text-[11px] font-medium transition ${
                loadWeightLbs === preset.value
                  ? "bg-cyan-500/25 text-cyan-200 ring-1 ring-cyan-400/50"
                  : "bg-slate-800/80 text-slate-400 hover:bg-slate-700/80 hover:text-slate-200"
              }`}
            >
              {preset.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1">
          <span className="mr-1 text-[11px] text-slate-400">Sample:</span>
          {INTERVAL_OPTIONS.map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => onIntervalChange(opt)}
              className={`rounded-md px-2 py-0.5 text-[11px] font-semibold transition ${
                intervalMiles === opt
                  ? "bg-teal-500/25 text-teal-200 ring-1 ring-teal-400/50"
                  : "bg-slate-800/80 text-slate-400 hover:bg-slate-700/80 hover:text-slate-200"
              }`}
            >
              {opt} mi
            </button>
          ))}
        </div>
      </div>

      {loadWeightLbs > 30000 && (
        <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-2.5 py-1.5 text-[11px] text-amber-200/90">
          {loadWeightLbs > 40000
            ? "Heavy Load (>40k lb): 35–44 mph winds escalate to Severe; 45–54 mph escalate to No Travel."
            : "Load >30k lb rule active: 45–54 mph winds escalate to No Travel."}
        </div>
      )}

      <button
        type="submit"
        disabled={loading}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-[#0e7490] to-[#0891b2] px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-cyan-950/50 transition hover:from-[#0891b2] hover:to-[#06b6d4] disabled:cursor-not-allowed disabled:opacity-60"
      >
        {loading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Analyzing 3 Routes &amp; Weather...
          </>
        ) : (
          <>
            <Route className="h-4 w-4" />
            Analyze 3 Routes
          </>
        )}
      </button>
    </form>
  );
}
