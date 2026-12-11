import { useQueries } from "@tanstack/react-query";
import { useMe } from "./auth";
import { apiFetch } from "./client";
import { useClubMutation, useViewerQuery } from "./clubs";

export type BookingStatus = "requested" | "confirmed" | "returned" | "cancelled";

export type GearInput = { name: string; spec: string | null; is_active: boolean };
export type Gear = GearInput & { id: number; club_id: number };
export type Booking = {
  id: number;
  gear_id: number;
  user_id: number;
  display_name: string;
  starts_at: string;
  ends_at: string;
  status: BookingStatus;
  created_at: string;
};

export const useGear = (clubId: number) => useViewerQuery<Gear[]>(["gear", clubId], `/clubs/${clubId}/gear`);

/** The organizer's queue: bookings still requested or confirmed. */
export const useOpenBookings = (clubId: number) =>
  useViewerQuery<Booking[]>(["open-bookings", clubId], `/clubs/${clubId}/bookings`);

/** Bookings of several gear items that overlap [from, to); club members only. */
export function useGearBookings(gearIds: number[], from: Date, to: Date) {
  const me = useMe();
  const query = new URLSearchParams({ from: from.toISOString(), to: to.toISOString() }).toString();
  return useQueries({
    queries: gearIds.map((id) => ({
      queryKey: ["club-data", me.data?.id ?? null, "bookings", id, query],
      queryFn: () => apiFetch<Booking[]>(`/gear/${id}/bookings?${query}`),
      enabled: !me.isPending,
      staleTime: 0,
    })),
    combine: (results) => ({
      data: results.every((r) => r.data) ? results.flatMap((r) => r.data ?? []) : undefined,
      error: results.find((r) => r.error)?.error ?? null,
    }),
  });
}

export const useCreateBooking = () =>
  useClubMutation(({ gearId, start, end }: { gearId: number; start: Date; end: Date }) =>
    apiFetch<Booking>(`/gear/${gearId}/bookings`, "POST", {
      starts_at: start.toISOString(),
      ends_at: end.toISOString(),
    }),
  );

export const useBookingStatus = () =>
  useClubMutation(({ id, status }: { id: number; status: BookingStatus }) =>
    apiFetch<Booking>(`/bookings/${id}`, "PATCH", { status }),
  );

export const useSaveGear = (clubId: number, gearId?: number) =>
  useClubMutation((input: GearInput) =>
    gearId === undefined
      ? apiFetch<Gear>(`/clubs/${clubId}/gear`, "POST", input)
      : apiFetch<Gear>(`/clubs/${clubId}/gear/${gearId}`, "PUT", input),
  );

export const useDeleteGear = (clubId: number) =>
  useClubMutation((gearId: number) => apiFetch<void>(`/clubs/${clubId}/gear/${gearId}`, "DELETE"));
