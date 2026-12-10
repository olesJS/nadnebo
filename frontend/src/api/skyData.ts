import { useQuery } from "@tanstack/react-query";

/** HYG stars to 4.0 mag (`public/data/stars.json`): J2000 α, δ in degrees. */
export type CatalogStar = { ra: number; dec: number; mag: number; name: string | null };
/** d3-celestial figure: polylines of [α, δ] J2000 degrees. */
export type ConstellationFigure = { id: string; rank: number; lines: [number, number][][] };

async function staticJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return (await response.json()) as T;
}

// Static files shipped with the frontend: fetched once per session.
export function useStarCatalog() {
  return useQuery({
    queryKey: ["sky-data", "stars"],
    queryFn: async () => (await staticJson<{ stars: CatalogStar[] }>("/data/stars.json")).stars,
    staleTime: Infinity,
  });
}

export function useConstellations() {
  return useQuery({
    queryKey: ["sky-data", "constellations"],
    queryFn: async () =>
      (await staticJson<{ constellations: ConstellationFigure[] }>("/data/constellations.json")).constellations,
    staleTime: Infinity,
  });
}
