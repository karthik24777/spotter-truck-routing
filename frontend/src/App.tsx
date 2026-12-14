import { useEffect, useMemo, useState, type FormEvent } from "react";
import { AlertCircle, BookOpen, Truck } from "lucide-react";
import { analyzeRoutes } from "./api";
import { CheckpointList } from "./components/CheckpointList";
import { ForecastSlider } from "./components/ForecastSlider";
import { RouteCards } from "./components/RouteCards";
import { RoutingMap } from "./components/RoutingMap";
import { RulesModal } from "./components/RulesModal";
import { TripForm } from "./components/TripForm";
import { PRESET_CORRIDORS, toLocalDateTimeInputValue, type PresetCorridor } from "./constants";
import type {
  AnalyzeRoutesResponse,
  Checkpoint,
  HeatmapMetric,
  IntervalMiles,
} from "./types";

export function App() {
  const defaultDeparture = useMemo(() => {
    const d = new Date();
    d.setMinutes(0, 0, 0);
    d.setHours(d.getHours() + 1);
    return toLocalDateTimeInputValue(d);
  }, []);

  const [origin, setOrigin] = useState(PRESET_CORRIDORS[0].origin);
  const [originCoords, setOriginCoords] = useState<{ lat: number; lon: number } | undefined>({
    lat: PRESET_CORRIDORS[0].originLat,
    lon: PRESET_CORRIDORS[0].originLon,
  });

  const [destination, setDestination] = useState(PRESET_CORRIDORS[0].destination);
  const [destCoords, setDestCoords] = useState<{ lat: number; lon: number } | undefined>({
    lat: PRESET_CORRIDORS[0].destinationLat,
    lon: PRESET_CORRIDORS[0].destinationLon,
  });

  const [departureLocal, setDepartureLocal] = useState(defaultDeparture);
  const [loadWeightLbs, setLoadWeightLbs] = useState(PRESET_CORRIDORS[0].loadWeightLbs);
  const [intervalMiles, setIntervalMiles] = useState<IntervalMiles>(25);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalyzeRoutesResponse | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [focusedCheckpoint, setFocusedCheckpoint] = useState<Checkpoint | null>(null);

  const [forecastHour, setForecastHour] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [heatmapMetric, setHeatmapMetric] = useState<HeatmapMetric>("risk");
  const [rulesOpen, setRulesOpen] = useState(false);

  // Advance 0-48h forecast playback smoothly when active.
  useEffect(() => {
    if (!isPlaying || !analysis) return;
    const maxHour = Math.max(0, analysis.heatmap.hours - 1);
    const id = window.setInterval(() => {
      setForecastHour((prev) => (prev >= maxHour ? 0 : prev + 1));
    }, 550);
    return () => window.clearInterval(id);
  }, [isPlaying, analysis]);

  const selectedRoute = useMemo(() => {
    if (!analysis) return null;
    return (
      analysis.routes.find((r) => r.id === selectedRouteId) ??
      analysis.routes[0] ??
      null
    );
  }, [analysis, selectedRouteId]);

  const runAnalysis = async (overrides?: {
    origin?: string;
    originCoords?: { lat: number; lon: number };
    destination?: string;
    destCoords?: { lat: number; lon: number };
    loadWeightLbs?: number;
  }) => {
    setError(null);
    setLoading(true);
    setIsPlaying(false);

    try {
      const depDate = new Date(departureLocal);
      const depIso = Number.isNaN(depDate.getTime())
        ? new Date().toISOString()
        : depDate.toISOString();

      const oCoords = overrides ? overrides.originCoords : originCoords;
      const dCoords = overrides ? overrides.destCoords : destCoords;

      const result = await analyzeRoutes({
        origin: overrides?.origin ?? origin,
        origin_lat: oCoords?.lat ?? null,
        origin_lon: oCoords?.lon ?? null,
        destination: overrides?.destination ?? destination,
        destination_lat: dCoords?.lat ?? null,
        destination_lon: dCoords?.lon ?? null,
        departure_time: depIso,
        load_weight_lbs: overrides?.loadWeightLbs ?? loadWeightLbs,
        interval_miles: intervalMiles,
      });

      setAnalysis(result);
      setSelectedRouteId(result.recommended_route_id ?? result.routes[0]?.id ?? null);
      setFocusedCheckpoint(null);
      setForecastHour(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze routes.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void runAnalysis();
  };

  const applyPreset = (preset: PresetCorridor) => {
    const oCoords = { lat: preset.originLat, lon: preset.originLon };
    const dCoords = { lat: preset.destinationLat, lon: preset.destinationLon };
    setOrigin(preset.origin);
    setOriginCoords(oCoords);
    setDestination(preset.destination);
    setDestCoords(dCoords);
    setLoadWeightLbs(preset.loadWeightLbs);
    void runAnalysis({
      origin: preset.origin,
      originCoords: oCoords,
      destination: preset.destination,
      destCoords: dCoords,
      loadWeightLbs: preset.loadWeightLbs,
    });
  };

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#07131a] text-slate-100">
      {/* Top Spotter Header */}
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-slate-800/90 bg-[#06242d] px-4 py-2.5">
        <div className="flex items-center gap-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-400/15 ring-1 ring-cyan-400/40">
            <Truck className="h-4.5 w-4.5 text-cyan-300" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold tracking-tight text-white">spotter</span>
              <span className="rounded bg-cyan-500/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-200">
                Weather-Aware Routing
              </span>
            </div>
            <p className="hidden text-[11px] text-slate-300/80 sm:block">
              ETA-synchronized freight weather risk &amp; 48-hour corridor heatmap
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="hidden text-[11px] text-slate-400 md:inline">Presets:</span>
          {PRESET_CORRIDORS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => applyPreset(preset)}
              disabled={loading}
              className="rounded-lg border border-cyan-500/25 bg-cyan-950/50 px-2.5 py-1 text-[11px] font-medium text-cyan-100 transition hover:border-cyan-400/60 hover:bg-cyan-900/50 disabled:opacity-50"
            >
              {preset.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setRulesOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/70 px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:bg-slate-800"
          >
            <BookOpen className="h-3.5 w-3.5 text-cyan-300" />
            Risk Rules
          </button>
        </div>
      </header>

      {/* Main Split Body */}
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        {/* Left Control & Route Summary Sidebar */}
        <aside className="flex w-full shrink-0 flex-col gap-4 overflow-y-auto border-b border-slate-800/90 bg-[#08151d] p-3.5 lg:w-[400px] lg:border-b-0 lg:border-r">
          <TripForm
            origin={origin}
            destination={destination}
            departureLocal={departureLocal}
            loadWeightLbs={loadWeightLbs}
            intervalMiles={intervalMiles}
            loading={loading}
            onOriginChange={(val, coords) => {
              setOrigin(val);
              setOriginCoords(coords);
            }}
            onDestinationChange={(val, coords) => {
              setDestination(val);
              setDestCoords(coords);
            }}
            onDepartureChange={setDepartureLocal}
            onWeightChange={setLoadWeightLbs}
            onIntervalChange={setIntervalMiles}
            onSubmit={handleSubmit}
          />

          {error && (
            <div className="flex items-start gap-2 rounded-xl border border-rose-500/40 bg-rose-950/40 p-3 text-xs text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
          )}

          {analysis && (
            <>
              <RouteCards
                routes={analysis.routes}
                selectedRouteId={selectedRoute?.id ?? null}
                onSelectRoute={(id) => {
                  setSelectedRouteId(id);
                  setFocusedCheckpoint(null);
                }}
              />

              <CheckpointList
                route={selectedRoute}
                selectedCheckpointIndex={focusedCheckpoint?.index ?? null}
                onSelectCheckpoint={(cp) => setFocusedCheckpoint(cp)}
              />
            </>
          )}
        </aside>

        {/* Map & 0-48h Heatmap Canvas */}
        <main className="relative min-h-[380px] flex-1">
          <RoutingMap
            analysis={analysis}
            selectedRouteId={selectedRoute?.id ?? null}
            focusedCheckpoint={focusedCheckpoint}
            forecastHour={forecastHour}
            heatmapMetric={heatmapMetric}
            showHeatmap={showHeatmap}
            onSelectRoute={(id) => {
              setSelectedRouteId(id);
              setFocusedCheckpoint(null);
            }}
            onSelectCheckpoint={(cp) => setFocusedCheckpoint(cp)}
          />

          {analysis && (
            <div className="pointer-events-none absolute inset-x-3 bottom-3 z-20">
              <ForecastSlider
                heatmap={analysis.heatmap}
                forecastHour={forecastHour}
                isPlaying={isPlaying}
                showHeatmap={showHeatmap}
                metric={heatmapMetric}
                onHourChange={(h) => {
                  setIsPlaying(false);
                  setForecastHour(h);
                }}
                onTogglePlay={() => setIsPlaying((p) => !p)}
                onToggleHeatmap={() => setShowHeatmap((v) => !v)}
                onMetricChange={setHeatmapMetric}
              />
            </div>
          )}
        </main>
      </div>

      <RulesModal open={rulesOpen} onClose={() => setRulesOpen(false)} />
    </div>
  );
}

export default App;
