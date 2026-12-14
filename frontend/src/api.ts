import type {
  AnalyzeRoutesRequest,
  AnalyzeRoutesResponse,
  GeocodeResult,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

export async function geocodePlaces(
  query: string,
  signal?: AbortSignal
): Promise<GeocodeResult[]> {
  if (query.trim().length < 2) return [];
  const res = await fetch(
    `${API_BASE}/api/geocode/?q=${encodeURIComponent(query.trim())}`,
    { signal }
  );
  if (!res.ok) return [];
  const data = (await res.json()) as { results?: GeocodeResult[] };
  return data.results ?? [];
}

export async function analyzeRoutes(
  payload: AnalyzeRoutesRequest,
  signal?: AbortSignal
): Promise<AnalyzeRoutesResponse> {
  const res = await fetch(`${API_BASE}/api/analyze-routes/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  const data = await res.json();
  if (!res.ok) {
    throw new Error(
      data?.error || "Unable to analyze routes. Please verify your inputs and try again."
    );
  }
  return data as AnalyzeRoutesResponse;
}
