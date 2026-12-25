import { defineConfig, devices } from "@playwright/test";

/**
 * One end-to-end test (docs/UI_SPEC.md check 7). Playwright starts both servers:
 * the FastAPI API in FIXTURE_MODE on a throwaway SQLite file (no LLM key needed),
 * and the Next.js dev server pointed at it. The test covers demo load → generate
 * → edit-to-wrong-value blocked → approve → client page unlocks → chat refusal.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3011",
    trace: "off",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "uv run alembic upgrade head && uv run uvicorn api.main:app --port 8011 --no-access-log",
      cwd: "..",
      url: "http://127.0.0.1:8011/api/health",
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        FIXTURE_MODE: "1",
        DATABASE_URL: "sqlite:///./e2e.db",
        WEB_ORIGIN: "http://127.0.0.1:3011",
        GENERATE_LIMIT_PER_HOUR: "1000",
      },
    },
    process.env.PLAYWRIGHT_FIREBASE_HOSTING === "1" ? {
      command: "firebase emulators:start --only hosting --project demo-finnova",
      cwd: "../logs/firebase-test",
      url: "http://127.0.0.1:3011",
      timeout: 120_000,
      reuseExistingServer: false,
    } : {
      command: "npm run dev -- --hostname 127.0.0.1 --port 3011",
      url: "http://127.0.0.1:3011",
      timeout: 120_000,
      reuseExistingServer: false,
      env: { NEXT_PUBLIC_API_URL: "http://127.0.0.1:8011" },
    },
  ],
});
