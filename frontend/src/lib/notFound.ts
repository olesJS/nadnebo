/** True for an API error that says the object does not exist (HTTP 404). */
export function isNotFound(error: unknown): boolean {
  return error instanceof Error && (error as { status?: unknown }).status === 404;
}

/** An id from the address: a positive whole number, otherwise `undefined` (no such page). */
export function parseId(raw: string | undefined): number | undefined {
  if (raw === undefined || !/^[1-9]\d{0,14}$/.test(raw)) return undefined;
  return Number(raw);
}
