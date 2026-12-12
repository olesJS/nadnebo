import { BASE_URL, deleteTestUsers } from "./support";

async function reachable(url: string): Promise<boolean> {
  try {
    return (await fetch(url, { signal: AbortSignal.timeout(5000) })).ok;
  } catch {
    return false;
  }
}

/** Fail fast with a clear message instead of 9 timeouts; remove accounts left by a broken run. */
export default async function globalSetup(): Promise<void> {
  if (!(await reachable(BASE_URL))) {
    throw new Error(`Frontend is not reachable at ${BASE_URL}: run \`make fe-dev\` (or set E2E_BASE_URL).`);
  }
  // Through the Vite proxy: checks the backend and the proxy together.
  if (!(await reachable(`${BASE_URL}/api/v1/health`))) {
    throw new Error("Backend is not reachable through the frontend proxy: run `make up`.");
  }
  const catalog = await fetch(`${BASE_URL}/api/v1/satellites`);
  if (catalog.ok && ((await catalog.json()) as { total: number }).total === 0) {
    throw new Error("The satellite catalog is empty: run `make import` first.");
  }
  deleteTestUsers();
}
