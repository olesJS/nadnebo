import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMe } from "./auth";
import { apiFetch } from "./client";

export type Visibility = "private" | "public";
export type ModerationStatus = "none" | "pending" | "approved" | "rejected";
export type Photo = { id: number; url: string; width: number; height: number };

export type ObservationInput = {
  norad_id: number | null;
  object_text: string | null;
  observed_at: string;
  location_id: number | null;
  rating: number | null;
  notes: string | null;
  visibility: Visibility;
};

/** What the public feed shows: no coordinates and no moderation details. */
export type PublicObservation = {
  id: number;
  author: string;
  norad_id: number | null;
  satellite_name: string | null;
  object_text: string | null;
  observed_at: string;
  location_name: string | null;
  rating: number | null;
  notes: string | null;
  photos: Photo[];
};

/** The author's (or the moderator's) view of a record. */
export type Observation = PublicObservation & {
  location_id: number | null;
  visibility: Visibility;
  moderation_status: ModerationStatus;
  reject_reason: string | null;
};

type FeedPage = { items: PublicObservation[]; total: number; page: number; page_size: number };
type SatelliteHit = { norad_id: number; name: string };

export function useMyObservations() {
  const me = useMe();
  return useQuery({
    queryKey: ["journal", "own", me.data?.id ?? null],
    queryFn: () => apiFetch<Observation[]>("/observations"),
    enabled: !!me.data,
    staleTime: 0, // a moderator may have decided meanwhile
  });
}

export function usePublicFeed(page: number) {
  return useQuery({
    queryKey: ["journal", "public", page],
    queryFn: () => apiFetch<FeedPage>(`/observations/public?page=${page}`),
    placeholderData: keepPreviousData,
    staleTime: 0,
  });
}

export function useModerationQueue() {
  const me = useMe();
  return useQuery({
    queryKey: ["journal", "queue", me.data?.id ?? null],
    queryFn: () => apiFetch<Observation[]>("/moderation/queue"),
    staleTime: 0,
  });
}

/** Catalogue search by name or NORAD number, for the record form. */
export function useSatelliteSearch(q: string) {
  return useQuery({
    queryKey: ["catalog", "search", q],
    queryFn: async () => (await apiFetch<{ items: SatelliteHit[] }>(`/satellites?q=${encodeURIComponent(q)}`)).items,
    enabled: q.length >= 2,
    placeholderData: keepPreviousData,
  });
}

/** Any change may move a record between the journal, the queue and the feed, also after an error. */
function useJournalMutation<V, R>(mutationFn: (variables: V) => Promise<R>) {
  const qc = useQueryClient();
  return useMutation({ mutationFn, onSettled: () => qc.invalidateQueries({ queryKey: ["journal"] }) });
}

export const useSaveObservation = () =>
  useJournalMutation(({ id, input }: { id?: number; input: ObservationInput }) =>
    id === undefined
      ? apiFetch<Observation>("/observations", "POST", input)
      : apiFetch<Observation>(`/observations/${id}`, "PUT", input),
  );

export const useUploadPhoto = () =>
  useJournalMutation(({ id, file }: { id: number; file: File }) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<Observation>(`/observations/${id}/photos`, "POST", form);
  });

export const useDeletePhoto = () =>
  useJournalMutation(({ id, photoId }: { id: number; photoId: number }) =>
    apiFetch<void>(`/observations/${id}/photos/${photoId}`, "DELETE"),
  );

export const useDeleteObservation = () =>
  useJournalMutation((id: number) => apiFetch<void>(`/observations/${id}`, "DELETE"));

export const useModerate = () =>
  useJournalMutation(({ id, decision, reason }: { id: number; decision: "approved" | "rejected"; reason?: string }) =>
    apiFetch<Observation>(`/moderation/observations/${id}`, "POST", { decision, reason }),
  );
