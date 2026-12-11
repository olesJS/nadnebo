// Pure rules of the gear booking timeline: 30-minute slots, two-click selection, overlap.
import { formatLocalDate, formatLocalStamp, formatLocalTime, fromKyivInput, toKyivInput } from "./time.ts";

export const SLOT_MS = 30 * 60_000;
const HOUR_MS = 60 * 60_000;
const MAX_SLOTS = 48;

export type Interval = { start: Date; end: Date };

/**
 * Slots of the night that begins on `day` ("YYYY-MM-DD"), Kyiv time: 17:00 to 07:00 of the next
 * day. With an event the window is instead 17:00–24:00, widened to cover the event with an hour
 * to spare on both sides (at most 24 h in all).
 */
export function timelineSlots(day: string, event?: Interval): Interval[] {
  const nextDay = new Date(Date.parse(`${day}T00:00:00Z`) + 24 * HOUR_MS).toISOString().slice(0, 10);
  let from = fromKyivInput(`${day}T17:00`)!.getTime();
  let to = fromKyivInput(`${nextDay}T${event ? "00:00" : "07:00"}`)!.getTime();
  if (event) {
    // Kyiv is a whole number of hours from UTC, so UTC half hours are local half hours too.
    from = Math.min(from, Math.floor((event.start.getTime() - HOUR_MS) / SLOT_MS) * SLOT_MS);
    to = Math.max(to, Math.ceil((event.end.getTime() + HOUR_MS) / SLOT_MS) * SLOT_MS);
  }
  const count = Math.min(Math.round((to - from) / SLOT_MS), MAX_SLOTS);
  return Array.from({ length: count }, (_, i) => ({
    start: new Date(from + i * SLOT_MS),
    end: new Date(from + (i + 1) * SLOT_MS),
  }));
}

/** The Kyiv calendar date of `d` as "YYYY-MM-DD". */
export const kyivDay = (d: Date): string => toKyivInput(d).slice(0, 10);

/** The evening of the current night: until 07:00 it is still the night begun the day before. */
export function nightOf(now: Date): string {
  const [day, time] = toKyivInput(now).split("T");
  if (time >= "07:00") return day;
  return new Date(Date.parse(`${day}T00:00:00Z`) - 24 * HOUR_MS).toISOString().slice(0, 10);
}

/** Slot indexes of the first and, once made, the second click in one gear row. */
export type Selection = { gearId: number; first: number; second: number | null };

/** The first click starts an interval, the second closes it, a third starts over. */
export function pickSlot(selection: Selection | null, gearId: number, slot: number): Selection {
  if (!selection || selection.gearId !== gearId || selection.second !== null) {
    return { gearId, first: slot, second: null };
  }
  return { ...selection, second: slot };
}

/** Selected slot indexes, both inclusive; the clicks may come in either order. */
export function selectedSlots({ first, second }: Selection): { lo: number; hi: number } {
  const other = second ?? first;
  return { lo: Math.min(first, other), hi: Math.max(first, other) };
}

export type BookedPeriod = { starts_at: string; ends_at: string; status: string };

/** Only these block the gear, as in the EXCLUDE constraint of the database. */
export const isActive = (b: BookedPeriod) => b.status === "requested" || b.status === "confirmed";

/**
 * The first active booking that overlaps the interval. A hint for the user only: the database
 * decides whether a booking is accepted.
 */
export function findOverlap<T extends BookedPeriod>(bookings: T[], { start, end }: Interval): T | undefined {
  // F14: [s1, e1) and [s2, e2) intersect iff s1 < e2 and s2 < e1.
  return bookings.find((b) => isActive(b) && Date.parse(b.starts_at) < end.getTime() && start.getTime() < Date.parse(b.ends_at));
}

/** The slots each active booking covers on screen: drawn as one block, midnight included. */
export function bookingBlocks<T extends BookedPeriod>(bookings: T[], slots: Interval[]) {
  return bookings.flatMap((booking) => {
    const covered = slots.flatMap((slot, i) => (findOverlap([booking], slot) ? [i] : []));
    return covered.length > 0 ? [{ booking, first: covered[0], count: covered.length }] : [];
  });
}

/** "16.01 18:00–20:00", or with both dates when the period runs past midnight. */
export function formatPeriod(startsAt: string, endsAt: string): string {
  const start = new Date(startsAt);
  const end = new Date(endsAt);
  // An end at exactly midnight still belongs to the day it closes.
  const sameDay = formatLocalDate(new Date(end.getTime() - 1)) === formatLocalDate(start);
  return sameDay
    ? `${formatLocalStamp(start)}–${formatLocalTime(end)}`
    : `${formatLocalStamp(start)} – ${formatLocalStamp(end)}`;
}
