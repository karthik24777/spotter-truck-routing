import { Award, AlertTriangle, Clock, MapPin } from "lucide-react";
import { RISK_BADGE_CLASSES, RISK_COLORS, formatDuration } from "../constants";
import type { RouteOption } from "../types";

interface Props {
  routes: RouteOption[];
  selectedRouteId: string | null;
  onSelectRoute: (routeId: string) => void;
}

export function RouteCards({ routes, selectedRouteId, onSelectRoute }: Props) {
  if (routes.length === 0) return null;

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          3 Route Options (Ranked)
        </h2>
        <span className="text-[11px] text-slate-500">Click to inspect</span>
      </div>

      {routes.map((route) => {
        const s = route.risk_summary;
        const isSelected = route.id === selectedRouteId;
        const total = Math.max(route.distance_miles, 0.1);
        const pct = (val: number) => `${Math.max(0, (val / total) * 100).toFixed(1)}%`;

        return (
          <button
            key={route.id}
            type="button"
            onClick={() => onSelectRoute(route.id)}
            className={`w-full rounded-xl border p-3 text-left transition ${
              isSelected
                ? "border-cyan-400/70 bg-[#0e2634] shadow-lg shadow-cyan-950/40"
                : "border-slate-800/90 bg-[#0b1b24]/85 hover:border-slate-700 hover:bg-[#0e222e]"
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-bold text-slate-300">
                    #{route.rank}
                  </span>
                  {route.is_recommended && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 ring-1 ring-emerald-500/40">
                      <Award className="h-3 w-3" />
                      Recommended
                    </span>
                  )}
                  {route.is_synthetic_alternative && (
                    <span className="rounded bg-slate-800/80 px-1.5 py-0.5 text-[10px] text-slate-400">
                      Alt Corridor
                    </span>
                  )}
                </div>
                <p className="mt-1 truncate text-sm font-semibold text-slate-100">
                  {route.name}
                </p>
              </div>

              <span
                className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                  RISK_BADGE_CLASSES[s.max_risk_slug]
                }`}
              >
                {s.max_risk_level}
              </span>
            </div>

            <div className="mt-2 flex items-center gap-4 text-xs text-slate-300">
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-cyan-400" />
                {route.distance_miles.toFixed(0)} mi
              </span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5 text-cyan-400" />
                {formatDuration(route.duration_seconds)}
              </span>
              <span className="text-slate-400">
                Avg risk: <strong className="text-slate-200">{s.average_risk.toFixed(2)}</strong>
              </span>
            </div>

            {/* Proportional route risk bar */}
            <div className="mt-2.5 flex h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div style={{ width: pct(s.low_miles), backgroundColor: RISK_COLORS.low }} />
              <div style={{ width: pct(s.moderate_miles), backgroundColor: RISK_COLORS.moderate }} />
              <div style={{ width: pct(s.high_miles), backgroundColor: RISK_COLORS.high }} />
              <div style={{ width: pct(s.severe_miles), backgroundColor: RISK_COLORS.severe }} />
              <div style={{ width: pct(s.no_travel_miles), backgroundColor: RISK_COLORS.no_travel }} />
            </div>

            <div className="mt-2 grid grid-cols-4 gap-1 text-[10px]">
              <div className="rounded bg-slate-900/70 px-1.5 py-1">
                <div className="text-slate-500">No Travel</div>
                <div className="font-semibold text-rose-300">{s.no_travel_miles.toFixed(1)} mi</div>
              </div>
              <div className="rounded bg-slate-900/70 px-1.5 py-1">
                <div className="text-slate-500">Severe</div>
                <div className="font-semibold text-red-300">{s.severe_miles.toFixed(1)} mi</div>
              </div>
              <div className="rounded bg-slate-900/70 px-1.5 py-1">
                <div className="text-slate-500">High</div>
                <div className="font-semibold text-orange-300">{s.high_miles.toFixed(1)} mi</div>
              </div>
              <div className="rounded bg-slate-900/70 px-1.5 py-1">
                <div className="text-slate-500">Low/Mod</div>
                <div className="font-semibold text-emerald-300">
                  {(s.low_miles + s.moderate_miles).toFixed(1)} mi
                </div>
              </div>
            </div>

            <p className="mt-2 flex items-start gap-1.5 text-[11px] leading-snug text-slate-400">
              {s.has_no_travel && (
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-400" />
              )}
              <span>{route.recommendation_reason}</span>
            </p>
          </button>
        );
      })}
    </div>
  );
}
