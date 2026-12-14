export type RiskSlug = "low" | "moderate" | "high" | "severe" | "no_travel";

export type RiskLabel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";

export type IntervalMiles = 10 | 25 | 50;

export type HeatmapMetric = "risk" | "wind" | "rain" | "snow";

export interface GeocodeResult {
  label: string;
  lat: number;
  lon: number;
}

export interface CheckpointWeather {
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  temp_f: number;
  weather_code: number;
}

export interface CheckpointRisk {
  level: RiskLabel;
  slug: RiskSlug;
  score: number;
  wind_risk: RiskLabel;
  rain_risk: RiskLabel;
  snow_risk: RiskLabel;
  load_rule_applied: string | null;
  reasons: string[];
}

export interface Checkpoint {
  index: number;
  mile: number;
  lat: number;
  lon: number;
  eta_seconds: number;
  eta_iso: string;
  is_origin: boolean;
  is_destination: boolean;
  weather: CheckpointWeather;
  risk: CheckpointRisk;
}

export interface RouteRiskSummary {
  no_travel_miles: number;
  severe_miles: number;
  high_miles: number;
  moderate_miles: number;
  low_miles: number;
  average_risk: number;
  max_risk_level: RiskLabel;
  max_risk_slug: RiskSlug;
  has_no_travel: boolean;
}

export interface RouteOption {
  id: string;
  rank: number;
  is_recommended: boolean;
  recommendation_reason: string;
  name: string;
  is_synthetic_alternative: boolean;
  distance_miles: number;
  duration_seconds: number;
  geometry: {
    type: "LineString";
    coordinates: [number, number][];
  };
  risk_summary: RouteRiskSummary;
  checkpoints: Checkpoint[];
}

export interface HeatmapPoint {
  lat: number;
  lon: number;
  risk: number[];
  wind: number[];
  rain: number[];
  snow: number[];
}

export interface CorridorHeatmap {
  hours: number;
  timestamps: string[];
  points: HeatmapPoint[];
}

export interface AnalyzeRoutesResponse {
  origin: GeocodeResult;
  destination: GeocodeResult;
  departure_time_iso: string;
  load_weight_lbs: number;
  interval_miles: IntervalMiles;
  recommended_route_id: string | null;
  routes: RouteOption[];
  heatmap: CorridorHeatmap;
}

export interface AnalyzeRoutesRequest {
  origin: string;
  origin_lat?: number | null;
  origin_lon?: number | null;
  destination: string;
  destination_lat?: number | null;
  destination_lon?: number | null;
  departure_time: string;
  load_weight_lbs: number;
  interval_miles: IntervalMiles;
}
