import { defineConfig, devices } from "@playwright/test";

/**
 * Needs the built site on :3000, reading an API whose database was filled by
 * apps/api/scripts/seed.py. See "Browser tests" in README.md.
 */
export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  workers: 3,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000", trace: "off" },
  projects: [
    { name: "desktop", use: devices["Desktop Chrome"] },
    { name: "phone", use: devices["Pixel 7"], testIgnore: /crawl|seo/ },
  ],
});
