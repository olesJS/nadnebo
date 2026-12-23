import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMe } from "./auth";
import { apiDownload, apiFetch } from "./client";

export type MembershipStatus = "pending" | "approved" | "rejected";
export type Membership = { club_role: "member" | "organizer"; status: MembershipStatus };

export type ClubInput = { name: string; city: string | null; description: string | null };
export type Club = ClubInput & {
  id: number;
  created_at: string;
  member_count: number;
  my_membership: Membership | null;
};
export type Member = Membership & { user_id: number; display_name: string; joined_at: string };

export type EventStatus = "planned" | "cancelled" | "finished";
export type RegistrationStatus = "registered" | "waitlisted" | "cancelled" | "attended" | "no_show";

export type EventInput = {
  title: string;
  description: string | null;
  starts_at: string;
  ends_at: string;
  place_name: string;
  lat: number;
  lon: number;
  capacity: number;
  status?: EventStatus; // only when editing
};
export type ClubEvent = Omit<EventInput, "status"> & {
  id: number;
  club_id: number;
  club_name: string;
  organizer_name: string;
  status: EventStatus;
  taken: number;
  waitlisted: number;
  my_registration: { status: RegistrationStatus; waitlist_position: number | null } | null;
};
export type Registration = { user_id: number; display_name: string; status: RegistrationStatus; created_at: string };

/** A candidate night of `GET /clubs/{id}/suggest-dates` (F15). */
export type SuggestedNight = {
  /** Date of the evening, "YYYY-MM-DD". */
  date: string;
  starts_at: string;
  ends_at: string;
  q: number;
  /** Share of the dark time under forecast; below 0.9 the night is ranked after full ones (F15). */
  weather_share: number;
  bright_passes: number;
  score: number;
};

export const isOrganizer = (m: Membership | null | undefined) => m?.status === "approved" && m.club_role === "organizer";

/**
 * Club data depends on who asks (own membership and registration), so the viewer is part of
 * every key. Seats change under other users' hands: refetch whenever a page is opened.
 */
export function useViewerQuery<T>(key: readonly unknown[], path: string, enabled = true) {
  const me = useMe();
  return useQuery({
    queryKey: ["club-data", me.data?.id ?? null, ...key],
    queryFn: () => apiFetch<T>(path),
    enabled: enabled && !me.isPending,
    staleTime: 0,
  });
}

export const useClubs = () => useViewerQuery<Club[]>(["clubs"], "/clubs");
export const useClub = (id: number | undefined) => useViewerQuery<Club>(["club", id], `/clubs/${id}`, id !== undefined);
export const useClubEvents = (id: number) => useViewerQuery<ClubEvent[]>(["events", id], `/clubs/${id}/events`);
export const useEvent = (id: number | undefined) =>
  useViewerQuery<ClubEvent>(["event", id], `/events/${id}`, id !== undefined);
export const useJoinRequests = (clubId: number, enabled: boolean) =>
  useViewerQuery<Member[]>(["requests", clubId], `/clubs/${clubId}/members?status=pending`, enabled);
export const useRegistrations = (eventId: number, enabled: boolean) =>
  useViewerQuery<Registration[]>(["registrations", eventId], `/events/${eventId}/registrations`, enabled);

export const useSuggestedNights = (clubId: number, query: string | undefined) =>
  useViewerQuery<SuggestedNight[]>(
    ["suggest", clubId, query],
    `/clubs/${clubId}/suggest-dates?${query}`,
    query !== undefined,
  );

/** A change touches counters on several pages, so all club data is refetched, also after an error. */
export function useClubMutation<V, R = void>(mutationFn: (variables: V) => Promise<R>) {
  const qc = useQueryClient();
  return useMutation({ mutationFn, onSettled: () => qc.invalidateQueries({ queryKey: ["club-data"] }) });
}

export const useSaveClub = (id?: number) =>
  useClubMutation((input: ClubInput) =>
    id === undefined ? apiFetch<Club>("/clubs", "POST", input) : apiFetch<Club>(`/clubs/${id}`, "PUT", input),
  );

export const useJoinClub = (id: number) => useClubMutation(() => apiFetch<Membership>(`/clubs/${id}/join`, "POST"));

export const useDecideRequest = (clubId: number) =>
  useClubMutation(({ userId, status }: { userId: number; status: "approved" | "rejected" }) =>
    apiFetch<Member>(`/clubs/${clubId}/members/${userId}`, "PATCH", { status }),
  );

export const useSaveEvent = (clubId: number, eventId?: number) =>
  useClubMutation((input: EventInput) =>
    eventId === undefined
      ? apiFetch<ClubEvent>(`/clubs/${clubId}/events`, "POST", input)
      : apiFetch<ClubEvent>(`/clubs/${clubId}/events/${eventId}`, "PUT", input),
  );

/** Deletion leaves the page of the deleted object, so its queries are dropped, not refetched. */
function useClubDelete(path: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<void>(path, "DELETE"),
    onSuccess: () => qc.removeQueries({ queryKey: ["club-data"] }),
  });
}
export const useDeleteClub = (id: number) => useClubDelete(`/clubs/${id}`);
export const useDeleteEvent = (clubId: number, eventId: number) => useClubDelete(`/clubs/${clubId}/events/${eventId}`);

export const useRegistration = (eventId: number) =>
  useClubMutation((action: "register" | "cancel") =>
    apiFetch<void>(`/events/${eventId}/register`, action === "register" ? "POST" : "DELETE"),
  );

export const useMarkAttendance = (eventId: number) =>
  useClubMutation((mark: { user_id: number; status: "attended" | "no_show" }) =>
    apiFetch<Registration[]>(`/events/${eventId}/attendance`, "PATCH", [mark]),
  );

/** Saves the monthly club report ("YYYY-MM") as a file through a temporary link. */
export const useDownloadClubReport = (clubId: number) =>
  useMutation({
    mutationFn: async (month: string) => {
      const { blob, filename } = await apiDownload(`/reports/club/${clubId}.xlsx?month=${month}`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    },
  });
