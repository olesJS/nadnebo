import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./client";
import type { Location } from "./locations";

/** One UTC hour of the dark time; percent, `null` when the forecast does not cover it. */
export type NightHour = {
  at: string;
  cloud_total: number | null;
  cloud_low: number | null;
  cloud_mid: number | null;
  cloud_high: number | null;
  cloud_eff: number | null;
};

/** One night of `GET /night-scores` (F13). Factors `w_*` are in [0, 1]. */
export type Night = {
  /** Date of the evening, "YYYY-MM-DD". */
  date: string;
  dark_start: string | null;
  dark_end: string | null;
  dark_hours: number;
  q: number | null;
  w_c: number | null;
  w_m: number;
  w_l: number;
  w_d: number;
  mean_cloud_eff: number | null;
  weather_share: number;
  moon_fraction: number | null;
  moon_up_share: number | null;
  bortle: number;
  hours: NightHour[];
};

export type NightScores = {
  location_id: number;
  coefficients: { k_h: number; k_m: number; k_l: number; t_ref_hours: number };
  nights: Night[];
};

const REFRESH_MS = 15 * 60 * 1000;

/** `GET /night-scores/point`: one night at any point, with the Moon's rise and set. */
export type PointNight = Night & { moonrise: string | null; moonset: string | null };

/** Signed-in users only; `userId` is in the key because Bortle comes from their locations. */
export function usePointNight(userId: number | undefined, lat: number, lon: number, date: string) {
  return useQuery({
    queryKey: ["night-point", userId, lat, lon, date],
    queryFn: () => apiFetch<PointNight>(`/night-scores/point?lat=${lat}&lon=${lon}&date=${date}`),
    enabled: userId !== undefined,
    staleTime: REFRESH_MS,
  });
}

export function useNightScores(location: Location | undefined) {
  return useQuery({
    // Everything F13 depends on, so that editing the location recomputes the scores.
    queryKey: ["night-scores", location?.id, location?.lat, location?.lon, location?.elevation_m, location?.bortle],
    queryFn: () => apiFetch<NightScores>(`/night-scores?location_id=${location!.id}&days=7`),
    enabled: location !== undefined,
    staleTime: REFRESH_MS,
    refetchInterval: REFRESH_MS,
  });
}
