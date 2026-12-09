import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./client";

/** A visible pass (`GET /passes/point`): times UTC, angles in degrees. */
export type Pass = {
  id: number;
  norad_id: number;
  name: string;
  rise_at: string;
  culm_at: string;
  set_at: string;
  rise_az: number;
  set_az: number;
  max_el: number;
  vis_start_at: string;
  vis_end_at: string;
  min_magnitude: number | null;
};

export type TrackPoint = { t: string; az: number; el: number; mag: number | null };

const REFRESH_MS = 5 * 60 * 1000; // pass ids change when the backend recomputes a cell

export function usePointPasses(lat: number, lon: number) {
  return useQuery({
    queryKey: ["passes", "point", lat, lon],
    queryFn: async () => (await apiFetch<{ items: Pass[] }>(`/passes/point?lat=${lat}&lon=${lon}`)).items,
    staleTime: REFRESH_MS,
    refetchInterval: REFRESH_MS,
  });
}

export function usePassTrack(passId: number | undefined) {
  return useQuery({
    queryKey: ["passes", "track", passId],
    queryFn: async () => (await apiFetch<{ points: TrackPoint[] }>(`/passes/${passId}/track`)).points,
    enabled: passId !== undefined,
    staleTime: Infinity,
  });
}
