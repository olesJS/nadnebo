// The nine user scenarios of THESIS_NOTES §3.3, in order, against the running site.
// Every account, the admin included, is created here and deleted in global teardown.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { CONTEXT, kyivDayMonth, kyivIsoDate, newAdmin, newUser, runLabel, testEmail, PASSWORD } from "./support";

test.describe.configure({ mode: "serial" });

const KYIV = { lat: "50.39", lon: "30.50" };
const CLUB = runLabel("Клуб наскрізного тесту");
const EVENT = "Спостереження (e2e)";
const GEAR = "Телескоп e2e";
const NOTE = runLabel("МКС над Голосієвом, дуже яскраво (e2e)");
const PHOTO = resolve(import.meta.dirname, "../public/textures/earth-night.jpg");

let organizer: BrowserContext | undefined;
let memberA: BrowserContext | undefined;
let memberB: BrowserContext | undefined;
let admin: BrowserContext | undefined;
let clubId = 0;
let eventId = 0;
let observationId: number | undefined;
let savedKl: string | undefined;

test.afterAll(async () => {
  // What the database cascade in teardown cannot undo: photo files and a global setting.
  if (observationId !== undefined) await memberA?.request.delete(`/api/v1/observations/${observationId}`);
  if (savedKl !== undefined && admin) {
    const page = await admin.newPage();
    await page.goto("/admin");
    await page.getByRole("button", { name: "Модель" }).click();
    await saveCoefficient(page, "k_l", savedKl);
  }
  for (const context of [organizer, memberA, memberB, admin]) await context?.close();
});

async function saveCoefficient(page: Page, key: string, value: string): Promise<void> {
  const field = page.getByRole("textbox", { name: `Значення ${key}` });
  await field.fill(value);
  const saved = page.waitForResponse((r) => r.url().includes("/admin/model-settings") && r.request().method() !== "GET");
  await field.locator("xpath=ancestor::tr").getByRole("button", { name: "Зберегти" }).click();
  expect((await saved).ok()).toBeTruthy();
}

/** The light-pollution factor w_l of the selected night, as printed: "0,67". */
async function lightFactor(page: Page): Promise<string> {
  await page.goto("/night");
  const text = await page.getByRole("region", { name: /^Ніч / }).innerText();
  const match = text.match(/Засвічення[\s\S]{0,40}?(\d,\d\d)/);
  expect(match, text).not.toBeNull();
  return match![1];
}

/** Pick an interval on the booking timeline of tomorrow evening: two clicks on slots. */
async function pickSlots(page: Page, from: string, to: string): Promise<void> {
  await page.goto(`/clubs/${clubId}`);
  await page.getByRole("textbox", { name: "Дата" }).fill(kyivIsoDate(1));
  await page.getByRole("button", { name: new RegExp(`^${GEAR} ${from}`) }).click();
  await page.getByRole("button", { name: new RegExp(`^${GEAR} ${to}`) }).click();
}

test("1. guest: globe and time slider", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("canvas").first()).toBeVisible();
  await expect(page.getByText(/об'єктів у вибірці \d+/)).toBeVisible();
  const slider = page.getByRole("slider", { name: "Зсув часу" });
  await slider.focus();
  for (let i = 0; i < 12; i++) await page.keyboard.press("ArrowRight");
  await expect(slider).toHaveAttribute("aria-valuetext", /^\+1 год/);
  await expect(page.getByRole("heading", { name: /^Над горизонтом о \d\d:\d\d/ })).toBeVisible();
  // "Зараз" returns to the real time and is disabled there.
  const live = page.getByRole("button", { name: "Зараз", exact: true });
  await live.click();
  await expect(slider).toHaveAttribute("aria-valuetext", /^зараз/);
  await expect(live).toBeDisabled();
  await expect(page.getByRole("heading", { name: /^Над горизонтом зараз/ })).toBeVisible();
  await page.getByRole("button", { name: "Пауза" }).click();
  for (let i = 0; i < 12; i++) await slider.press("ArrowLeft");
  await live.click();
  await expect(slider).toHaveAttribute("aria-valuetext", /^зараз/);
  await expect(page.getByRole("button", { name: "Пауза" })).toBeVisible();

  // Filters: kept in the URL, the same state in a new tab.
  const filters = page.getByRole("search", { name: "Фільтри супутників" });
  await filters.getByRole("combobox", { name: "Орбіта" }).selectOption("GEO");
  await expect(page).toHaveURL(/orbit=GEO/);
  const count = filters.getByRole("status");
  await expect(count).toContainText(/показано \d+ з \d+/);
  const geoText = await count.textContent();
  await page.reload();
  await expect(count).toHaveText(geoText!);
  const copy = await page.context().newPage();
  await copy.goto(page.url());
  await expect(copy.getByRole("search", { name: "Фільтри супутників" }).getByRole("combobox", { name: "Орбіта" })).toHaveValue("GEO");
  await copy.close();

  // The table above the horizon follows the same filters, plus a minimum elevation; "N з M" counts it.
  const sky = page.getByRole("region", { name: /^Над горизонтом/ });
  const skyCount = sky.getByRole("status");
  await expect(skyCount).toHaveText(/^\d+ з \d+$/);
  await filters.getByRole("combobox", { name: "Орбіта" }).selectOption("");
  await sky.getByRole("combobox", { name: "Висота від" }).selectOption("30");
  await expect(page).toHaveURL(/minEl=30/);
  await filters.getByRole("searchbox", { name: "Пошук" }).fill("немає-такого");
  await expect(page).toHaveURL(/q=/);
  await expect(skyCount).toHaveText(/^0 з [1-9]\d*$/);
  await expect(sky.getByText("За цими фільтрами нічого немає.")).toBeVisible();
  await sky.getByRole("button", { name: "Скинути фільтри" }).click();
  await expect(page).not.toHaveURL(/minEl=|q=|orbit=/);
  await expect(filters.getByRole("searchbox", { name: "Пошук" })).toHaveValue("");
});

test("2. guest: passes and sky dome for coordinates", async ({ page }) => {
  await page.goto("/passes");
  const point = page.getByRole("form", { name: "Точка спостереження" });
  await point.getByRole("textbox", { name: "Широта, °" }).fill("50.45");
  await point.getByRole("textbox", { name: "Довгота, °" }).fill("30.52");
  await point.getByRole("button", { name: "Показати прольоти" }).click();
  // A new grid cell is computed on the server: a few seconds.
  const firstPass = page.getByRole("region", { name: "Видимі прольоти", exact: true }).getByRole("row").nth(1);
  await expect(firstPass).toBeVisible({ timeout: 60_000 });
  await firstPass.getByRole("button").click();
  await expect(page.getByRole("img", { name: /^Карта неба над локацією .* з траєкторією прольоту/ })).toBeVisible();

  // Group (LEO groups only) and search by name or NORAD; kept in the URL, counted, reset at once.
  const list = page.getByRole("region", { name: "Видимі прольоти", exact: true });
  const group = list.getByRole("combobox", { name: "Група:" });
  await expect(group.locator("option", { hasText: "Навігаційні (GNSS)" })).toHaveCount(0);
  await group.selectOption("stations");
  await expect(page).toHaveURL(/group=stations/);
  await expect(list.getByRole("status")).toHaveText(/^\d+ з [1-9]\d*$/);
  await list.getByRole("searchbox", { name: "Пошук:" }).fill("немає-такого");
  await expect(page).toHaveURL(/q=/);
  await expect(list.getByRole("status")).toHaveText(/^0 з /);
  await expect(list.getByText("За цими фільтрами прольотів немає.")).toBeVisible();
  await list.getByRole("button", { name: "Скинути фільтри" }).first().click();
  await expect(page).not.toHaveURL(/group=|q=/);
  await expect(list.getByRole("row").nth(1)).toBeVisible();
});

test("3. registration, saved location, night index", async ({ browser }) => {
  test.setTimeout(180_000);
  organizer = await browser.newContext(CONTEXT);
  const page = await organizer.newPage();
  await page.goto("/register");
  await page.getByRole("textbox", { name: "Ім'я" }).fill("Організатор (e2e)");
  await page.getByRole("textbox", { name: "Email" }).fill(testEmail("organizer"));
  await page.getByRole("textbox", { name: "Пароль", exact: true }).fill(PASSWORD);
  await page.getByRole("textbox", { name: "Повторіть пароль" }).fill(PASSWORD);
  await page.getByRole("button", { name: "Зареєструватися" }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/register"));

  await page.goto("/passes");
  await page.getByRole("button", { name: "Зберегти як локацію" }).click();
  const form = page.getByRole("form", { name: "Нова локація" });
  await form.getByRole("textbox", { name: "Назва" }).fill("Київ, Голосіїв (e2e)");
  await form.getByRole("textbox", { name: "Широта, °" }).fill(KYIV.lat);
  await form.getByRole("textbox", { name: "Довгота, °" }).fill(KYIV.lon);
  await form.locator("button[type=submit]").click();
  await expect(page.getByRole("button", { name: "Змінити" })).toBeVisible();

  // A new location fetches its forecast; without `make ephemeris` DE421 downloads now.
  await page.goto("/night");
  await expect(page.getByRole("button", { name: /найкраща/ })).toBeVisible({ timeout: 150_000 });
  const night = page.getByRole("region", { name: /^Ніч / });
  await expect(night).toContainText("Q = 100");
  await expect(night.getByRole("img", { name: "Погодинна хмарність темного часу" })).toBeVisible();
});

test("4. club and event on a recommended night", async () => {
  const page = await organizer!.newPage();
  await page.goto("/clubs");
  await page.getByRole("button", { name: "Створити клуб" }).click();
  const club = page.getByRole("form", { name: "Новий клуб" });
  await club.getByRole("textbox", { name: "Назва клубу" }).fill(CLUB);
  await club.getByRole("textbox", { name: "Місто" }).fill("Київ");
  await club.getByRole("textbox", { name: "Опис" }).fill("Клуб наскрізного тесту (e2e).");
  await club.getByRole("button", { name: "Створити клуб" }).click();
  await page.waitForURL(/\/clubs\/\d+$/);
  clubId = Number(new URL(page.url()).pathname.split("/").pop());

  await page.getByRole("button", { name: "Нова подія" }).click();
  const form = page.getByRole("form", { name: "Нова подія" });
  await form.getByRole("textbox", { name: "Назва події" }).fill(EVENT);
  await form.getByRole("textbox", { name: "Місць" }).fill("2");
  await form.getByRole("textbox", { name: "Місце", exact: true }).fill("Голосіївський парк");
  await form.getByRole("button", { name: "Підібрати" }).click();
  const nights = form
    .getByRole("region", { name: "Найкращі ночі" })
    .getByRole("row")
    .filter({ has: page.getByRole("button", { name: "Обрати" }) });
  await expect(nights.first()).toBeVisible({ timeout: 60_000 });
  // Tonight's 20:00 may already be past: take the best night after today.
  await nights.filter({ hasNotText: kyivDayMonth(0) }).first().getByRole("button", { name: "Обрати" }).click();
  await expect(form.getByRole("textbox", { name: "Початок (за Києвом)" })).toHaveValue(/T20:00$/);
  await expect(form.getByRole("textbox", { name: "Кінець (за Києвом)" })).toHaveValue(/T23:00$/);
  await form.getByRole("button", { name: "Створити подію" }).click();
  await page.waitForURL(/\/events\/\d+$/);
  eventId = Number(new URL(page.url()).pathname.split("/").pop());
  await expect(page.getByRole("heading", { level: 1, name: EVENT })).toBeVisible();
  await expect(page.getByText("індекс ночі").first()).toBeVisible();
});

test("5. registration, waitlist, cancellation and promotion", async ({ browser }) => {
  memberA = await newUser(browser, "member-a", "Учасник А (e2e)");
  memberB = await newUser(browser, "member-b", "Учасниця Б (e2e)");
  for (const member of [memberA, memberB]) {
    const page = await member.newPage();
    await page.goto(`/clubs/${clubId}`);
    await page.getByRole("button", { name: "Вступити в клуб" }).click();
    await expect(page.getByText("Заявку подано")).toBeVisible();
  }
  const org = await organizer!.newPage();
  await org.goto(`/clubs/${clubId}`);
  for (const name of ["Учасник А (e2e)", "Учасниця Б (e2e)"]) {
    await org.getByRole("button", { name: `Прийняти: ${name}` }).click();
    await expect(org.getByRole("button", { name: `Прийняти: ${name}` })).toBeHidden();
  }

  await org.goto(`/events/${eventId}`);
  await org.getByRole("button", { name: "Записатися" }).click();
  await expect(org.getByRole("img", { name: "Зайнято місць: 1 з 2" })).toBeVisible();

  const a = await memberA.newPage();
  await a.goto(`/events/${eventId}`);
  await a.getByRole("button", { name: "Записатися" }).click();
  await expect(a.getByRole("img", { name: "Зайнято місць: 2 з 2" })).toBeVisible();

  const b = await memberB.newPage();
  await b.goto(`/events/${eventId}`);
  await b.getByRole("button", { name: "У лист очікування" }).click();
  await expect(b.getByText("Ви в листі очікування: позиція 1.")).toBeVisible();

  await a.getByRole("button", { name: "Скасувати запис" }).click();
  await expect(a.getByRole("button", { name: "У лист очікування" })).toBeVisible();

  await b.reload();
  await expect(b.getByText(/^Ви записані\./)).toBeVisible();
  const unread = await (await memberB.request.get("/api/v1/notifications?unread=1")).json();
  expect(unread.map((n: { title: string }) => n.title)).toContain("Вас переведено з листа очікування");

  // «Прочитати все» in the bell clears the list.
  await b.getByRole("button", { name: /^Сповіщення/ }).click();
  await b.getByRole("menuitem", { name: "Прочитати все" }).click();
  await expect(b.getByText("Нових сповіщень немає.")).toBeVisible();
  expect(await (await memberB.request.get("/api/v1/notifications?unread=1")).json()).toEqual([]);
});

test("6. gear booking and an overlapping attempt", async () => {
  const org = await organizer!.newPage();
  await org.goto(`/clubs/${clubId}`);
  await org.getByRole("button", { name: "Додати обладнання" }).click();
  const form = org.getByRole("form", { name: "Нове обладнання" });
  await form.getByRole("textbox", { name: "Назва" }).fill(GEAR);
  await form.getByRole("textbox", { name: "Характеристики" }).fill("Дзеркало 203 мм (e2e)");
  await form.getByRole("button", { name: "Додати" }).click();
  await expect(org.getByRole("region", { name: "Обладнання клубу" })).toContainText(GEAR);

  const a = await memberA!.newPage();
  await pickSlots(a, "19:00", "20:30");
  await expect(a.getByText(`${GEAR}: ${kyivDayMonth(1)} 19:00–21:00`)).toBeVisible();
  await a.getByRole("button", { name: "Забронювати" }).click();
  await expect(a.getByText("Заявку створено")).toBeVisible();

  const b = await memberB!.newPage();
  await pickSlots(b, "20:00", "21:30");
  await expect(b.getByText(/^Перетин з бронюванням Учасник А \(e2e\)/)).toBeVisible();

  // The database decides, not the page: a direct overlapping request is refused too.
  const gear = await (await memberB!.request.get(`/api/v1/clubs/${clubId}/gear`)).json();
  const gearId = gear.find((g: { name: string }) => g.name === GEAR).id;
  const own = await (await memberA!.request.get(`/api/v1/gear/${gearId}/bookings`)).json();
  const taken = own.find((x: { status: string }) => x.status === "requested");
  const halfHour = 30 * 60_000;
  const res = await memberB!.request.post(`/api/v1/gear/${gearId}/bookings`, {
    data: {
      starts_at: new Date(Date.parse(taken.starts_at) + halfHour).toISOString(),
      ends_at: new Date(Date.parse(taken.ends_at) + halfHour).toISOString(),
    },
  });
  expect(res.status()).toBe(409);
  const body = await res.json();
  expect(body.code).toBe("booking_conflict");
  expect(body.conflict.display_name).toBe("Учасник А (e2e)");
});

test("7. observation with a photo, moderation, public feed", async ({ browser, page: guest }) => {
  const a = await memberA!.newPage();
  await a.goto("/journal");
  await a.getByRole("button", { name: "Додати запис" }).click();
  const form = a.getByRole("form", { name: "Новий запис" });
  await form.getByRole("textbox", { name: /Пошук у каталозі/ }).fill("ISS");
  const satellite = form.getByRole("combobox", { name: "Супутник" });
  await expect(satellite.locator("option")).not.toHaveCount(1);
  await satellite.selectOption({ index: 1 });
  await form.getByRole("textbox", { name: "Нотатки" }).fill(NOTE);
  await form.getByRole("combobox", { name: "Видимість" }).selectOption("public");
  await form.locator("input[type=file]").setInputFiles(PHOTO);
  await form.getByRole("button", { name: "Зберегти запис" }).click();
  await expect(a.getByText("на модерації").first()).toBeVisible();
  const own = await (await memberA!.request.get("/api/v1/observations")).json();
  observationId = own.find((o: { notes: string }) => o.notes === NOTE).id;

  admin = await newAdmin(browser);
  const mod = await admin.newPage();
  await mod.goto("/admin/moderation");
  const entry = mod.locator("main li, main article").filter({ hasText: NOTE }).first();
  await entry.getByRole("button", { name: "Схвалити" }).click();
  await expect(mod.getByText(NOTE)).toBeHidden();

  await guest.goto("/journal");
  await expect(guest.getByText(NOTE)).toBeVisible();
  const photo = guest.locator("main li, main article").filter({ hasText: NOTE }).locator("img").first();
  await expect(photo).toBeVisible();
  // Re-encoded on upload: 4096 px wide originally, at most 2000 px now.
  expect(await photo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(2000);
});

test("8. admin: orbit import, model coefficient, club report", async () => {
  const page = await admin!.newPage();
  await page.goto("/admin");
  await page.getByRole("button", { name: "Імпорт" }).click();
  const run = page.waitForResponse((r) => r.url().endsWith("/admin/imports/celestrak/run"));
  await page.getByRole("button", { name: "CelesTrak: усі групи" }).click();
  // The 2-hour rule still applies to a manual run: either a fresh import or "skipped".
  const runs = await (await run).json();
  expect(runs.length).toBeGreaterThan(0);
  for (const r of runs) expect(["ok", "skipped"]).toContain(r.status);
  await expect(page.getByRole("region", { name: "Журнал імпорту" })).toContainText(runs[0].source);

  // A featured satellite gets a permanent label on the globe.
  await page.getByRole("button", { name: "Супутники", exact: true }).click();
  await page.getByRole("searchbox", { name: "Назва або NORAD" }).or(page.getByRole("textbox", { name: "Назва або NORAD" })).fill("25544");
  await page.getByRole("button", { name: "Знайти" }).click();
  const featured = page.getByRole("checkbox", { name: /^Рекомендований: ISS/ });
  const wasFeatured = await featured.isChecked();
  if (!wasFeatured) {
    await featured.click(); // controlled by the server state: it flips after the response
    await expect(featured).toBeChecked();
  }
  const globe = await admin!.newPage();
  await globe.goto("/?featured=1");
  await expect(globe.getByRole("search", { name: "Фільтри супутників" }).getByRole("status")).toHaveText(/показано [1-9]\d* з/);
  if (!wasFeatured) {
    await featured.click();
    await expect(featured).not.toBeChecked();
  }

  const night = await organizer!.newPage();
  const before = await lightFactor(night);
  await page.getByRole("button", { name: "Модель" }).click();
  savedKl = await page.getByRole("textbox", { name: "Значення k_l" }).inputValue();
  const changed = Number(savedKl) >= 3 ? Number(savedKl) - 2 : Number(savedKl) + 2;
  await saveCoefficient(page, "k_l", String(changed));
  expect(await lightFactor(night)).not.toBe(before);
  await saveCoefficient(page, "k_l", savedKl);
  savedKl = undefined;
  expect(await lightFactor(night)).toBe(before);

  const club = await organizer!.newPage();
  await club.goto(`/clubs/${clubId}`);
  const [download] = await Promise.all([
    club.waitForEvent("download"),
    club.getByRole("button", { name: "Завантажити XLSX" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(new RegExp(`^club-${clubId}-\\d{4}-\\d{2}\\.xlsx$`));
  const file = readFileSync((await download.path())!);
  expect(file.subarray(0, 2).toString()).toBe("PK"); // a zip container
  // File names in a zip are stored uncompressed: three sheets.
  for (const sheet of [1, 2, 3]) expect(file.includes(`xl/worksheets/sheet${sheet}.xml`)).toBeTruthy();
});

test("9. night mode, kept after reload, phone width", async () => {
  const page = await organizer!.newPage();
  await page.goto("/passes");
  const toggle = page.getByRole("button", { name: "Ніч" });
  await toggle.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`/events/${eventId}`);
  await expect(page.getByRole("heading", { level: 1, name: EVENT })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();

  // On a phone the filters fold into "Фільтри"; opened, they still fit the screen.
  for (const [url, region] of [
    ["/passes", page.getByRole("region", { name: "Видимі прольоти", exact: true })],
    ["/", page.getByRole("search", { name: "Фільтри супутників" })],
  ] as const) {
    await page.goto(url);
    const fold = region.getByRole("button", { name: /^Фільтри/ });
    await expect(fold).toHaveAttribute("aria-expanded", "false");
    await expect(region.getByRole("combobox", { name: /^Група/ })).toBeHidden();
    await fold.click();
    await expect(region.getByRole("combobox", { name: /^Група/ })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  }
});
