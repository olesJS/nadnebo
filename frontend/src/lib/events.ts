// Pure rules of the event page: the seat counter and what the visitor can do.

export const SEAT_CELLS = 12;

export type Seats = { cells: number; filled: number };

/**
 * One cell per seat up to 12; a larger event is scaled to 12 cells, where "all filled" still
 * means that there is no free seat and any taken seat shows at least one cell.
 */
export function seatCells(taken: number, capacity: number): Seats {
  if (capacity <= SEAT_CELLS) return { cells: capacity, filled: Math.min(taken, capacity) };
  if (taken >= capacity) return { cells: SEAT_CELLS, filled: SEAT_CELLS };
  const filled = Math.floor((taken * SEAT_CELLS) / capacity);
  return { cells: SEAT_CELLS, filled: taken > 0 ? Math.max(filled, 1) : 0 };
}

export type RegistrationState =
  | "cancelled" // the event is cancelled
  | "closed" // the event has started or is finished
  | "guest"
  | "not_member"
  | "registered"
  | "waitlisted"
  | "full" // may join the waitlist
  | "open";

export type RegistrationInput = {
  status: "planned" | "cancelled" | "finished";
  startsAt: Date;
  taken: number;
  capacity: number;
  mine: string | null;
  signedIn: boolean;
  approvedMember: boolean;
};

/** Mirrors the checks of the backend (`services/events.py`), which stays the authority. */
export function registrationState(e: RegistrationInput, now: Date): RegistrationState {
  if (e.status === "cancelled") return "cancelled";
  if (e.status !== "planned" || e.startsAt <= now) return "closed";
  if (!e.signedIn) return "guest";
  // An existing registration can be cancelled even after leaving the club.
  if (e.mine === "registered") return "registered";
  if (e.mine === "waitlisted") return "waitlisted";
  if (!e.approvedMember) return "not_member";
  return e.taken >= e.capacity ? "full" : "open";
}
