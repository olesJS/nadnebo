import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./client";

/** One row of `GET /meta/accuracy`: our math against Skyfield. */
export type AccuracyCheck = {
  id: string;
  name: string;
  formulas: string;
  requirement: number;
  unit: string;
  n: number;
  max: number;
  mean: number;
};

export type Accuracy = {
  generated_at: string;
  skyfield_version: string;
  reference: string;
  checks: AccuracyCheck[];
};

export function useAccuracy() {
  return useQuery({
    queryKey: ["meta", "accuracy"],
    queryFn: () => apiFetch<Accuracy>("/meta/accuracy"),
    staleTime: Infinity, // a static file, changes only with a new release
  });
}
