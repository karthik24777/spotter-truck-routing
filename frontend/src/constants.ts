import type { RiskSlug } from "./types";

export const RISK_COLORS: Record<RiskSlug, string> = {
  low: "#22c55e",
  moderate: "#eab308",
  high: "#f97316",
  severe: "#ef4444",
  no_travel: "#e11d48",
};

export const RISK_BADGE_CLASSES: Record<RiskSlug, string> = {
  low: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35",
  moderate: "bg-amber-500/15 text-amber-300 border-amber-500/35",
  high: "bg-orange-500/15 text-orange-300 border-orange-500/35",
  severe: "bg-red-500/15 text-red-300 border-red-500/40",
  no_travel: "bg-rose-600/25 text-rose-200 border-rose-500/60",
};

export interface PresetCorridor {
  label: string;
  origin: string;
  originLat: number;
  originLon: number;
  destination: string;
  destinationLat: number;
  destinationLon: number;
  loadWeightLbs: number;
}

export const PRESET_CORRIDORS: PresetCorridor[] = [
  {
    label: "Denver → Omaha",
    origin: "Denver, Colorado, United States",
    originLat: 39.7392,
    originLon: -104.9903,
    destination: "Omaha, Nebraska, United States",
    destinationLat: 41.2565,
    destinationLon: -95.9345,
    loadWeightLbs: 38000,
  },
  {
    label: "Chicago → Minneapolis",
    origin: "Chicago, Illinois, United States",
    originLat: 41.8781,
    originLon: -87.6298,
    destination: "Minneapolis, Minnesota, United States",
    destinationLat: 44.9778,
    destinationLon: -93.265,
    loadWeightLbs: 44000,
  },
  {
    label: "Salt Lake → Cheyenne",
    origin: "Salt Lake City, Utah, United States",
    originLat: 40.7608,
    originLon: -111.891,
    destination: "Cheyenne, Wyoming, United States",
    destinationLat: 41.14,
    destinationLon: -104.8202,
    loadWeightLbs: 32000,
  },
];

export function formatDuration(seconds: number): string {
  const totalMins = Math.max(1, Math.round(seconds / 60));
  const hours = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  if (hours === 0) return `${mins}m`;
  return `${hours}h ${mins}m`;
}

export function formatShortTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function toLocalDateTimeInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}
