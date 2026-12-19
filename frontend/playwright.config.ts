import { defineConfig } from "@playwright/test";
import { CONTEXT } from "./e2e/support";

// End-to-end scenarios against running servers (`make up`, `make fe-dev`); run with `make e2e`.
export default defineConfig({
  testDir: "./e2e",
  outputDir: "./e2e/.results",
  globalSetup: "./e2e/global-setup.ts",
  globalTeardown: "./e2e/global-teardown.ts",
  // One shared story (club → event → bookings), so the scenarios run in order in one worker.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [["list"]],
  use: {
    ...CONTEXT,
    // The installed Google Chrome: no browser download.
    channel: "chrome",
    headless: true,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
});
