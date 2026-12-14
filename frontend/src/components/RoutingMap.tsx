import { useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { Layers, Maximize2, Moon, Sun } from "lucide-react";
import { RISK_COLORS, formatDuration, formatShortTime } from "../constants";
import type {
  AnalyzeRoutesResponse,
  Checkpoint,
  HeatmapMetric,
  RouteOption,
} from "../types";

interface Props {
  analysis: AnalyzeRoutesResponse | null;
  selectedRouteId: string | null;
  focusedCheckpoint: Checkpoint | null;
  forecastHour: number;
  heatmapMetric: HeatmapMetric;
  showHeatmap: boolean;
  onSelectRoute: (routeId: string) => void;
  onSelectCheckpoint: (cp: Checkpoint) => void;
}

const EMPTY_FC: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};

function buildPopupNode(cp: Checkpoint, routeName: string): HTMLElement {
  const root = document.createElement("div");
  root.className = "min-w-[220px] space-y-1.5 text-xs";

  const header = document.createElement("div");
  header.className = "flex items-center justify-between gap-2 border-b border-slate-700/80 pb-1.5";

  const title = document.createElement("span");
  title.className = "font-bold text-slate-100";
  title.textContent = cp.is_origin
    ? "Origin (Mile 0)"
    : cp.is_destination
      ? `Destination (Mile ${cp.mile.toFixed(0)})`
      : `Checkpoint Mile ${cp.mile.toFixed(0)}`;

  const badge = document.createElement("span");
  badge.className = "rounded-full px-2 py-0.5 text-[10px] font-bold text-slate-950";
  badge.style.backgroundColor = RISK_COLORS[cp.risk.slug];
  badge.textContent = cp.risk.level;

  header.append(title, badge);
  root.appendChild(header);

  const meta = document.createElement("div");
  meta.className = "text-[11px] text-slate-400";
  meta.textContent = `${routeName} • ETA ${formatShortTime(cp.eta_iso)}`;
  root.appendChild(meta);

  const grid = document.createElement("div");
  grid.className = "grid grid-cols-2 gap-1.5 pt-0.5 text-[11px] text-slate-200";
  const rows: [string, string][] = [
    ["Wind", `${cp.weather.wind_mph.toFixed(1)} mph (gust ${cp.weather.gust_mph.toFixed(0)})`],
    ["Rain", `${cp.weather.rain_in_hr.toFixed(2)} in/hr`],
    ["Snow", `${cp.weather.snow_in_hr.toFixed(2)} in/hr`],
    ["Temp", `${cp.weather.temp_f.toFixed(0)} °F`],
  ];
  for (const [k, v] of rows) {
    const cell = document.createElement("div");
    cell.className = "rounded bg-slate-800/80 px-2 py-1";
    const lbl = document.createElement("div");
    lbl.className = "text-[10px] text-slate-400";
    lbl.textContent = k;
    const val = document.createElement("div");
    val.className = "font-semibold";
    val.textContent = v;
    cell.append(lbl, val);
    grid.appendChild(cell);
  }
  root.appendChild(grid);

  if (cp.risk.reasons.length > 0) {
    const reasonsBox = document.createElement("div");
    reasonsBox.className = "rounded bg-slate-900/90 px-2 py-1 text-[10px] text-slate-300";
    reasonsBox.textContent = cp.risk.reasons.join(" • ");
    root.appendChild(reasonsBox);
  }

  return root;
}

export function RoutingMap({
  analysis,
  selectedRouteId,
  focusedCheckpoint,
  forecastHour,
  heatmapMetric,
  showHeatmap,
  onSelectRoute,
  onSelectCheckpoint,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const mapLoadedRef = useRef(false);
  const [basemap, setBasemap] = useState<"dark" | "light">("dark");
  const [showAllCheckpoints, setShowAllCheckpoints] = useState(false);

  const selectedRoute: RouteOption | null = useMemo(() => {
    if (!analysis) return null;
    return (
      analysis.routes.find((r) => r.id === selectedRouteId) ??
      analysis.routes[0] ??
      null
    );
  }, [analysis, selectedRouteId]);

  const onSelectRouteRef = useRef(onSelectRoute);
  onSelectRouteRef.current = onSelectRoute;
  const onSelectCheckpointRef = useRef(onSelectCheckpoint);
  onSelectCheckpointRef.current = onSelectCheckpoint;
  const routesRef = useRef<RouteOption[]>([]);
  routesRef.current = analysis?.routes ?? [];

  // Initialize MapLibre once with dual dark/light raster layers for instant theme switching.
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          "esri-dark-base": {
            type: "raster",
            tiles: [
              "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
            ],
            tileSize: 256,
            attribution: "&copy; Esri, HERE, Garmin, OpenStreetMap contributors",
          },
          "esri-dark-ref": {
            type: "raster",
            tiles: [
              "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
            ],
            tileSize: 256,
          },
          "osm-light": {
            type: "raster",
            tiles: [
              "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            ],
            tileSize: 256,
            attribution: "&copy; OpenStreetMap contributors",
          },
        },
        layers: [
          {
            id: "basemap-dark",
            type: "raster",
            source: "esri-dark-base",
            layout: { visibility: "visible" },
          },
          {
            id: "basemap-dark-ref",
            type: "raster",
            source: "esri-dark-ref",
            layout: { visibility: "visible" },
          },
          {
            id: "basemap-light",
            type: "raster",
            source: "osm-light",
            layout: { visibility: "none" },
          },
        ],
      },
      center: [-98.5795, 39.8283],
      zoom: 4.1,
      attributionControl: { compact: true },
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");

    map.on("load", () => {
      map.addSource("corridor-heatmap-src", { type: "geojson", data: EMPTY_FC });
      map.addSource("routes-src", { type: "geojson", data: EMPTY_FC });
      map.addSource("checkpoints-src", { type: "geojson", data: EMPTY_FC });
      map.addSource("endpoints-src", { type: "geojson", data: EMPTY_FC });

      map.addLayer({
        id: "corridor-heatmap-layer",
        type: "heatmap",
        source: "corridor-heatmap-src",
        paint: {
          "heatmap-weight": ["get", "weight"],
          "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 3, 0.9, 6, 1.4, 10, 2.0],
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 24, 5, 42, 7, 65, 10, 96],
          "heatmap-opacity": 0.72,
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0,
            "rgba(0, 0, 0, 0)",
            0.12,
            "rgba(16, 185, 129, 0.40)",
            0.34,
            "rgba(234, 179, 8, 0.68)",
            0.56,
            "rgba(249, 115, 22, 0.82)",
            0.78,
            "rgba(239, 68, 68, 0.90)",
            1.0,
            "rgba(225, 29, 72, 0.96)",
          ],
        },
      });

      map.addLayer({
        id: "routes-alt-line",
        type: "line",
        source: "routes-src",
        filter: ["==", ["get", "selected"], false],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#94a3b8",
          "line-width": 3.5,
          "line-opacity": 0.52,
          "line-dasharray": [2, 1.5],
        },
      });

      map.addLayer({
        id: "routes-selected-casing",
        type: "line",
        source: "routes-src",
        filter: ["==", ["get", "selected"], true],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#06202a",
          "line-width": 8.5,
          "line-opacity": 0.9,
        },
      });

      map.addLayer({
        id: "routes-selected-line",
        type: "line",
        source: "routes-src",
        filter: ["==", ["get", "selected"], true],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": [
            "case",
            ["get", "is_recommended"],
            "#22d3ee",
            "#a78bfa",
          ],
          "line-width": 4.5,
          "line-opacity": 0.95,
        },
      });

      map.addLayer({
        id: "checkpoints-circles",
        type: "circle",
        source: "checkpoints-src",
        paint: {
          "circle-radius": [
            "case",
            ["==", ["get", "selected_route"], true],
            6.5,
            4.5,
          ],
          "circle-color": [
            "match",
            ["get", "risk_slug"],
            "low",
            RISK_COLORS.low,
            "moderate",
            RISK_COLORS.moderate,
            "high",
            RISK_COLORS.high,
            "severe",
            RISK_COLORS.severe,
            "no_travel",
            RISK_COLORS.no_travel,
            RISK_COLORS.low,
          ],
          "circle-stroke-color": "#07131a",
          "circle-stroke-width": 2,
          "circle-opacity": [
            "case",
            ["==", ["get", "selected_route"], true],
            0.96,
            0.55,
          ],
        },
      });

      map.addLayer({
        id: "endpoints-circles",
        type: "circle",
        source: "endpoints-src",
        paint: {
          "circle-radius": 9,
          "circle-color": ["get", "color"],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2.5,
        },
      });

      map.on("click", "routes-alt-line", (e) => {
        const routeId = e.features?.[0]?.properties?.id as string | undefined;
        if (routeId) onSelectRouteRef.current(routeId);
      });

      map.on("mouseenter", "routes-alt-line", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "routes-alt-line", () => {
        map.getCanvas().style.cursor = "";
      });

      map.on("click", "checkpoints-circles", (e) => {
        const props = e.features?.[0]?.properties;
        if (!props) return;
        const route = routesRef.current.find((r) => r.id === props.route_id);
        const cp = route?.checkpoints.find((c) => c.index === Number(props.cp_index));
        if (route && cp) {
          onSelectRouteRef.current(route.id);
          onSelectCheckpointRef.current(cp);
        }
      });

      map.on("mouseenter", "checkpoints-circles", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "checkpoints-circles", () => {
        map.getCanvas().style.cursor = "";
      });

      mapLoadedRef.current = true;
    });

    mapRef.current = map;
    return () => {
      popupRef.current?.remove();
      map.remove();
      mapRef.current = null;
      mapLoadedRef.current = false;
    };
  }, []);

  // Toggle dark/light basemap smoothly without reloading data layers.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoadedRef.current) return;
    map.setLayoutProperty("basemap-dark", "visibility", basemap === "dark" ? "visible" : "none");
    map.setLayoutProperty("basemap-dark-ref", "visibility", basemap === "dark" ? "visible" : "none");
    map.setLayoutProperty("basemap-light", "visibility", basemap === "light" ? "visible" : "none");
  }, [basemap]);

  // Toggle heatmap layer visibility.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoadedRef.current) return;
    map.setLayoutProperty(
      "corridor-heatmap-layer",
      "visibility",
      showHeatmap ? "visible" : "none"
    );
  }, [showHeatmap]);

  // Update routes, checkpoints, and endpoint GeoJSON whenever selection or analysis changes.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const applyRouteLayers = () => {
      if (!mapLoadedRef.current) return;
      const routeSrc = map.getSource("routes-src") as maplibregl.GeoJSONSource | undefined;
      const cpSrc = map.getSource("checkpoints-src") as maplibregl.GeoJSONSource | undefined;
      const endSrc = map.getSource("endpoints-src") as maplibregl.GeoJSONSource | undefined;
      if (!routeSrc || !cpSrc || !endSrc) return;

      if (!analysis) {
        routeSrc.setData(EMPTY_FC);
        cpSrc.setData(EMPTY_FC);
        endSrc.setData(EMPTY_FC);
        return;
      }

      const activeId = selectedRoute?.id ?? null;

      routeSrc.setData({
        type: "FeatureCollection",
        features: analysis.routes.map((r) => ({
          type: "Feature",
          properties: {
            id: r.id,
            selected: r.id === activeId,
            is_recommended: r.is_recommended,
          },
          geometry: r.geometry,
        })),
      });

      const cpRoutes = showAllCheckpoints
        ? analysis.routes
        : selectedRoute
          ? [selectedRoute]
          : [];

      cpSrc.setData({
        type: "FeatureCollection",
        features: cpRoutes.flatMap((r) =>
          r.checkpoints.map((cp) => ({
            type: "Feature",
            properties: {
              route_id: r.id,
              cp_index: cp.index,
              risk_slug: cp.risk.slug,
              selected_route: r.id === activeId,
            },
            geometry: {
              type: "Point",
              coordinates: [cp.lon, cp.lat],
            },
          }))
        ),
      });

      endSrc.setData({
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: { color: "#22c55e" },
            geometry: {
              type: "Point",
              coordinates: [analysis.origin.lon, analysis.origin.lat],
            },
          },
          {
            type: "Feature",
            properties: { color: "#38bdf8" },
            geometry: {
              type: "Point",
              coordinates: [analysis.destination.lon, analysis.destination.lat],
            },
          },
        ],
      });
    };

    if (mapLoadedRef.current) {
      applyRouteLayers();
    } else {
      map.once("load", applyRouteLayers);
    }
  }, [analysis, selectedRoute, showAllCheckpoints]);

  // Fit bounds when a new route analysis arrives.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !analysis || analysis.routes.length === 0) return;

    const fitAll = () => {
      const bounds = new maplibregl.LngLatBounds();
      for (const route of analysis.routes) {
        for (const coord of route.geometry.coordinates) {
          bounds.extend(coord);
        }
      }
      if (!bounds.isEmpty()) {
        map.fitBounds(bounds, {
          padding: { top: 70, right: 60, bottom: 165, left: 60 },
          duration: 750,
        });
      }
    };

    if (mapLoadedRef.current) {
      fitAll();
    } else {
      map.once("load", fitAll);
    }
  }, [analysis]);

  // Update 0-48h WebGL heatmap GeoJSON in <2ms on slider scrub.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const applyHeatmap = () => {
      if (!mapLoadedRef.current) return;
      const heatSrc = map.getSource("corridor-heatmap-src") as
        | maplibregl.GeoJSONSource
        | undefined;
      if (!heatSrc) return;

      if (!analysis) {
        heatSrc.setData(EMPTY_FC);
        return;
      }

      const h = Math.max(0, Math.min(forecastHour, analysis.heatmap.hours - 1));
      heatSrc.setData({
        type: "FeatureCollection",
        features: analysis.heatmap.points.map((pt) => {
          let weight = 0.1;
          if (heatmapMetric === "risk") {
            const score = pt.risk[h] ?? 1;
            weight = 0.14 + ((score - 1) / 4) * 0.86;
          } else if (heatmapMetric === "wind") {
            weight = Math.min(1, Math.max(0.08, (pt.wind[h] ?? 0) / 58));
          } else if (heatmapMetric === "rain") {
            weight = Math.min(1, Math.max(0.06, (pt.rain[h] ?? 0) / 1.05));
          } else if (heatmapMetric === "snow") {
            weight = Math.min(1, Math.max(0.06, (pt.snow[h] ?? 0) / 3.1));
          }

          return {
            type: "Feature",
            properties: { weight },
            geometry: {
              type: "Point",
              coordinates: [pt.lon, pt.lat],
            },
          };
        }),
      });
    };

    if (mapLoadedRef.current) {
      applyHeatmap();
    } else {
      map.once("load", applyHeatmap);
    }
  }, [analysis, forecastHour, heatmapMetric]);

  // Open popup and ease map when user picks a checkpoint.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !focusedCheckpoint || !selectedRoute) return;

    popupRef.current?.remove();
    const popup = new maplibregl.Popup({ offset: 12, maxWidth: "290px" })
      .setLngLat([focusedCheckpoint.lon, focusedCheckpoint.lat])
      .setDOMContent(buildPopupNode(focusedCheckpoint, selectedRoute.name))
      .addTo(map);
    popupRef.current = popup;

    map.easeTo({
      center: [focusedCheckpoint.lon, focusedCheckpoint.lat],
      duration: 450,
    });
  }, [focusedCheckpoint, selectedRoute]);

  const handleFitRoutes = () => {
    const map = mapRef.current;
    if (!map || !analysis) return;
    const bounds = new maplibregl.LngLatBounds();
    for (const r of analysis.routes) {
      for (const c of r.geometry.coordinates) bounds.extend(c);
    }
    if (!bounds.isEmpty()) {
      map.fitBounds(bounds, {
        padding: { top: 70, right: 60, bottom: 165, left: 60 },
        duration: 600,
      });
    }
  };

  return (
    <div className="relative h-full w-full overflow-hidden">
      <div ref={containerRef} className="h-full w-full" />

      {/* Top-left floating map controls & active route HUD */}
      <div className="pointer-events-none absolute left-3 top-3 right-14 flex flex-wrap items-start justify-between gap-2">
        {selectedRoute && (
          <div className="pointer-events-auto rounded-xl border border-slate-700/80 bg-[#091821]/90 px-3 py-2 text-xs shadow-xl backdrop-blur-md">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-cyan-300">{selectedRoute.name}</span>
              <span className="text-slate-400">
                {selectedRoute.distance_miles.toFixed(0)} mi &bull;{" "}
                {formatDuration(selectedRoute.duration_seconds)}
              </span>
            </div>
            <div className="mt-0.5 text-[11px] text-slate-300">
              Max Risk: <strong>{selectedRoute.risk_summary.max_risk_level}</strong> &bull;{" "}
              {selectedRoute.checkpoints.length} checkpoints (every {analysis?.interval_miles} mi)
            </div>
          </div>
        )}

        <div className="pointer-events-auto ml-auto flex items-center gap-1.5">
          {analysis && (
            <>
              <button
                type="button"
                onClick={() => setShowAllCheckpoints((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium shadow-md backdrop-blur-md transition ${
                  showAllCheckpoints
                    ? "border-cyan-400/60 bg-cyan-500/20 text-cyan-200"
                    : "border-slate-700/80 bg-[#091821]/90 text-slate-300 hover:bg-slate-800"
                }`}
                title="Show checkpoints for all 3 routes vs selected route"
              >
                <Layers className="h-3.5 w-3.5" />
                {showAllCheckpoints ? "All Route Pins" : "Selected Pins"}
              </button>

              <button
                type="button"
                onClick={handleFitRoutes}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700/80 bg-[#091821]/90 px-2.5 py-1.5 text-[11px] font-medium text-slate-300 shadow-md backdrop-blur-md hover:bg-slate-800"
                title="Re-center map on routes"
              >
                <Maximize2 className="h-3.5 w-3.5" />
                Fit
              </button>
            </>
          )}

          <button
            type="button"
            onClick={() => setBasemap((b) => (b === "dark" ? "light" : "dark"))}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700/80 bg-[#091821]/90 px-2.5 py-1.5 text-[11px] font-medium text-slate-300 shadow-md backdrop-blur-md hover:bg-slate-800"
            title="Switch basemap style"
          >
            {basemap === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {basemap === "dark" ? "Light" : "Dark"}
          </button>
        </div>
      </div>

      {!analysis && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-6">
          <div className="max-w-md rounded-2xl border border-slate-700/70 bg-[#091821]/88 p-6 text-center shadow-2xl backdrop-blur-md">
            <div className="mx-auto mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-500/15 text-cyan-300 ring-1 ring-cyan-400/30">
              <Layers className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-slate-100">
              Weather-Aware Freight Corridor Planner
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
              Enter an origin, destination, departure time, and load weight (or pick a quick
              corridor preset above) to evaluate 3 route alternatives with ETA-synced weather
              checkpoints and a 0–48 hour corridor heatmap.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
