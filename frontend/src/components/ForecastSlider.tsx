import { Eye, EyeOff, Pause, Play } from "lucide-react";
import { RISK_COLORS, formatShortTime } from "../constants";
import type { CorridorHeatmap, HeatmapMetric } from "../types";

interface Props {
  heatmap: CorridorHeatmap;
  forecastHour: number;
  isPlaying: boolean;
  showHeatmap: boolean;
  metric: HeatmapMetric;
  onHourChange: (hour: number) => void;
  onTogglePlay: () => void;
  onToggleHeatmap: () => void;
  onMetricChange: (metric: HeatmapMetric) => void;
}

const METRICS: { id: HeatmapMetric; label: string }[] = [
  { id: "risk", label: "Risk" },
  { id: "wind", label: "Wind" },
  { id: "rain", label: "Rain" },
  { id: "snow", label: "Snow" },
];

export function ForecastSlider({
  heatmap,
  forecastHour,
  isPlaying,
  showHeatmap,
  metric,
  onHourChange,
  onTogglePlay,
  onToggleHeatmap,
  onMetricChange,
}: Props) {
  const maxHour = Math.max(0, heatmap.hours - 1);
  const currentTs = heatmap.timestamps[forecastHour];

  return (
    <div className="pointer-events-auto mx-auto w-full max-w-4xl rounded-2xl border border-slate-700/80 bg-[#091821]/92 px-4 py-3 shadow-2xl backdrop-blur-md">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onTogglePlay}
            className="flex h-8 w-8 items-center justify-center rounded-full bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/40 transition hover:bg-cyan-500/30"
            title={isPlaying ? "Pause forecast playback" : "Play 0-48h forecast"}
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 pl-0.5" />}
          </button>
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-100">
              <span>Corridor Forecast Heatmap</span>
              <span className="rounded bg-cyan-500/20 px-1.5 py-0.5 text-[11px] font-bold text-cyan-300">
                +{forecastHour}h
              </span>
            </div>
            <div className="text-[11px] text-slate-400">
              {currentTs ? formatShortTime(currentTs) : ""}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded-lg bg-slate-900/80 p-0.5 ring-1 ring-slate-800">
            {METRICS.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => onMetricChange(m.id)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                  metric === m.id
                    ? "bg-cyan-500/25 text-cyan-200"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={onToggleHeatmap}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition ${
              showHeatmap
                ? "border-cyan-500/40 bg-cyan-500/15 text-cyan-200"
                : "border-slate-700 bg-slate-900/70 text-slate-400"
            }`}
          >
            {showHeatmap ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
            Heatmap
          </button>
        </div>
      </div>

      <div className="mt-2.5 flex items-center gap-3">
        <span className="w-8 text-[11px] font-medium text-slate-400">0h</span>
        <input
          type="range"
          min={0}
          max={maxHour}
          step={1}
          value={forecastHour}
          onChange={(e) => onHourChange(Number(e.target.value))}
          aria-label="0 to 48 hour forecast slider"
          className="h-1.5 flex-1 cursor-pointer appearance-none rounded-lg bg-slate-700 accent-cyan-400"
        />
        <span className="w-9 text-right text-[11px] font-medium text-slate-400">
          +{maxHour}h
        </span>
      </div>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-400">
        <div className="flex flex-wrap items-center gap-3">
          {(
            [
              ["Low", RISK_COLORS.low],
              ["Moderate", RISK_COLORS.moderate],
              ["High", RISK_COLORS.high],
              ["Severe", RISK_COLORS.severe],
              ["No Travel", RISK_COLORS.no_travel],
            ] as const
          ).map(([label, color]) => (
            <span key={label} className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: color }}
              />
              {label}
            </span>
          ))}
        </div>
        <span className="text-slate-500">
          Checkpoints use exact arrival ETA; heatmap previews corridor at +{forecastHour}h
        </span>
      </div>
    </div>
  );
}
