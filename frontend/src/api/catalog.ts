import { useQuery } from "@tanstack/react-query";
import type { OMMJsonObject } from "satellite.js";
import { apiFetch } from "./client";

/** Newest element set of one satellite (`GET /elements/current`). */
export type CurrentElement = { norad_id: number; name: string; epoch: string; omm: OMMJsonObject };

type CurrentElements = { group: string | null; count: number; items: CurrentElement[] };

const REFRESH_MS = 60 * 60 * 1000; // the backend imports new elements every 6 h

export function useCurrentElements() {
  return useQuery({
    queryKey: ["catalog", "elements"],
    queryFn: async () => (await apiFetch<CurrentElements>("/elements/current")).items,
    staleTime: REFRESH_MS,
    refetchInterval: REFRESH_MS,
  });
}
