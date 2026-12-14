import { CloudRain, Snowflake, Wind } from "lucide-react";
import { RISK_BADGE_CLASSES, formatShortTime } from "../constants";
import type { Checkpoint, RouteOption } from "../types";

interface Props {
  route: RouteOption | null;
  selectedCheckpointIndex: number | null;
  onSelectCheckpoint: (cp: Checkpoint) => void;
}

export function CheckpointList({
  route,
  selectedCheckpointIndex,
  onSelectCheckpoint,
}: Props) {
  if (!route) return null;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Checkpoints ({route.checkpoints.length})
        </h2>
        <span className="text-[11px] text-slate-500">{route.name}</span>
      </div>

      <div className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
        {route.checkpoints.map((cp) => {
          const isSelected = cp.index === selectedCheckpointIndex;
          const label = cp.is_origin
            ? "Origin"
            : cp.is_destination
              ? `Dest (${cp.mile.toFixed(0)} mi)`
              : `Mile ${cp.mile.toFixed(0)}`;

          return (
            <button
              key={cp.index}
              type="button"
              onClick={() => onSelectCheckpoint(cp)}
              className={`w-full rounded-lg border px-2.5 py-2 text-left transition ${
                isSelected
                  ? "border-cyan-400/70 bg-[#102b3a]"
                  : "border-slate-800/80 bg-[#0b1b24]/75 hover:border-slate-700 hover:bg-[#0e222e]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-slate-100">{label}</span>
                  <span className="text-[11px] text-slate-400">
                    {formatShortTime(cp.eta_iso)}
                  </span>
                </div>
                <span
                  className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                    RISK_BADGE_CLASSES[cp.risk.slug]
                  }`}
                >
                  {cp.risk.level}
                </span>
              </div>

              <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[11px] text-slate-300">
                <span className="inline-flex items-center gap-1">
                  <Wind className="h-3 w-3 text-cyan-400" />
                  {cp.weather.wind_mph.toFixed(1)} mph
                </span>
                <span className="inline-flex items-center gap-1">
                  <CloudRain className="h-3 w-3 text-sky-400" />
                  {cp.weather.rain_in_hr.toFixed(2)} in/hr
                </span>
                <span className="inline-flex items-center gap-1">
                  <Snowflake className="h-3 w-3 text-indigo-300" />
                  {cp.weather.snow_in_hr.toFixed(2)} in/hr
                </span>
                <span className="text-slate-400">{cp.weather.temp_f.toFixed(0)}°F</span>
              </div>

              {cp.risk.load_rule_applied && (
                <div className="mt-1 rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-medium text-rose-200">
                  {cp.risk.load_rule_applied}
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
