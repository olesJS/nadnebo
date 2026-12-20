import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMe } from "./auth";
import { apiFetch } from "./client";

export type Notification = {
  id: number;
  type: string;
  title: string;
  body: string | null;
  link: string | null;
  read_at: string | null;
  created_at: string;
};

/** The server never returns more than this many notifications. */
export const NOTIFICATIONS_LIMIT = 50;

const POLL_MS = 60_000;

/** Unread notifications of the signed-in user, polled once a minute (SPEC §3 М9). */
export function useUnreadNotifications() {
  const me = useMe();
  return useQuery({
    queryKey: ["notifications", me.data?.id ?? null],
    queryFn: () => apiFetch<Notification[]>("/notifications?unread=1"),
    enabled: !!me.data,
    refetchInterval: POLL_MS,
    staleTime: 0,
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<Notification>(`/notifications/${id}/read`, "PATCH"),
    onSettled: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

export function useMarkAllRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<{ updated: number }>("/notifications/read-all", "POST"),
    onSettled: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}
