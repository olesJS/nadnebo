import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "./client";

export type LocationInput = {
  name: string;
  lat: number;
  lon: number;
  elevation_m: number;
  bortle: number;
  is_default: boolean;
};
export type Location = LocationInput & { id: number };

const KEY = ["locations"] as const;

/** The signed-in user's saved locations (`/me/locations`). */
export function useLocations(enabled: boolean) {
  return useQuery({ queryKey: KEY, queryFn: () => apiFetch<Location[]>("/me/locations"), enabled });
}

export function useSaveLocation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: LocationInput }) =>
      id === undefined
        ? apiFetch<Location>("/me/locations", "POST", input)
        : apiFetch<Location>(`/me/locations/${id}`, "PUT", input),
    // Returned, so the mutation finishes only once the list holds the saved location.
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

export function useDeleteLocation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/me/locations/${id}`, "DELETE"),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}
