// Shared helpers for the end-to-end scenarios (THESIS_NOTES §3.3).
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { expect, type Browser, type BrowserContext } from "@playwright/test";

export const BASE_URL = process.env.E2E_BASE_URL ?? "http://localhost:5173";

/** Context options for every page: desktop size, Ukrainian locale, Kyiv time zone. */
export const CONTEXT = {
  baseURL: BASE_URL,
  locale: "uk-UA",
  timezoneId: "Europe/Kyiv",
  viewport: { width: 1440, height: 900 },
};

/** Every test account lives on this domain; teardown deletes all of them. */
export const TEST_DOMAIN = "e2e.example.com";
export const PASSWORD = "e2e-pass-12345";
const RUN = Date.now().toString(36);

export function testEmail(who: string): string {
  return `${who}-${RUN}@${TEST_DOMAIN}`;
}

export function runLabel(text: string): string {
  return `${text} ${RUN}`;
}

/** Calendar date in Kyiv `offsetDays` from today: "2026-12-13" (for date inputs). */
export function kyivIsoDate(offsetDays = 0): string {
  const at = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Kyiv" }).format(at);
}

/** Day and month in Kyiv as the UI prints them: "13.12". */
export function kyivDayMonth(offsetDays = 0): string {
  const at = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("uk-UA", { timeZone: "Europe/Kyiv", day: "2-digit", month: "2-digit" }).format(at);
}

/** A new browser context with a freshly registered, signed-in observer. */
export async function newUser(browser: Browser, who: string, name: string): Promise<BrowserContext> {
  const context = await browser.newContext(CONTEXT);
  const res = await context.request.post("/api/v1/auth/register", {
    data: { email: testEmail(who), password: PASSWORD, display_name: name },
  });
  expect(res.status(), `register ${who}`).toBe(201);
  return context;
}

/** A browser context signed in as an existing account. */
export async function signIn(browser: Browser, email: string, password: string): Promise<BrowserContext> {
  const context = await browser.newContext(CONTEXT);
  const res = await context.request.post("/api/v1/auth/login", { data: { email, password } });
  expect(res.status(), `sign in ${email}`).toBe(200);
  return context;
}

/**
 * SQL in the database container. The API has no way to delete a user or to make the first
 * admin, so test accounts are promoted and removed here; everything else goes through the UI.
 */
function psql(sql: string): string {
  return execFileSync(
    "docker",
    [
      "compose", "exec", "-T", "db", "psql", "-v", "ON_ERROR_STOP=1", "-q",
      "-U", process.env.POSTGRES_USER ?? "nadnebo",
      "-d", process.env.POSTGRES_DB ?? "nadnebo",
      "-c", sql,
    ],
    { cwd: resolve(import.meta.dirname, "../.."), encoding: "utf8" },
  ).trim();
}

/** A new signed-in admin: registered like anyone, then promoted (only test accounts). */
export async function newAdmin(browser: Browser): Promise<BrowserContext> {
  await (await newUser(browser, "admin", "Адміністратор (e2e)")).close();
  psql(`UPDATE users SET role = 'admin' WHERE email = '${testEmail("admin")}' AND email LIKE '%@${TEST_DOMAIN}';`);
  return signIn(browser, testEmail("admin"), PASSWORD);
}

/**
 * Delete every test account and the clubs they created (events, gear and bookings go with
 * the club; records, memberships and notifications with the user: ON DELETE CASCADE).
 */
export function deleteTestUsers(): void {
  const users = `SELECT id FROM users WHERE email LIKE '%@${TEST_DOMAIN}'`;
  psql(`DELETE FROM clubs WHERE created_by IN (${users}); DELETE FROM users WHERE id IN (${users});`);
}
