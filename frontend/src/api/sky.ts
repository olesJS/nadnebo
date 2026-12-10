import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./client";

/** Point on Earth where the Sun is at the zenith (`GET /sky/sun`), degrees. */
export type SubsolarPoint = { at: string; lat: number; lon: number };

const NOW_REFRESH_MS = 60_000; // the subsolar point moves 0.25° per minute

/** Subsolar point at `at`, or now (refreshed every minute) when `at` is omitted. */
export function useSubsolarPoint(at?: Date) {
  const iso = at?.toISOString();
  return useQuery({
    queryKey: ["sky", "sun", iso ?? "now"],
    queryFn: () => apiFetch<SubsolarPoint>(iso ? `/sky/sun?at=${encodeURIComponent(iso)}` : "/sky/sun"),
    refetchInterval: iso ? false : NOW_REFRESH_MS,
    staleTime: iso ? Infinity : NOW_REFRESH_MS,
    placeholderData: (previous) => previous,
  });
}
