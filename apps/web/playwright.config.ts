import { defineConfig, devices } from "@playwright/test";

// Browser tests of the main flow. Starts its own API (fresh SQLite demo data, no AI key, no
// Google) and web app on separate ports, so it never touches real data or sends email.
const API = "http://localhost:8100";
const WEB = "http://localhost:3100";
const python = process.env.E2E_PYTHON ?? (process.platform === "win32" ? ".venv\\Scripts\\python" : "python");
export const PASSWORD = "e2e-test-password";

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: WEB, trace: "retain-on-failure", viewport: { width: 1440, height: 900 } },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } }],
  webServer: [
    {
      command: `${python} -m scripts.seed --reset && ${python} -m uvicorn app.main:app --port 8100`,
      cwd: "../api",
      url: `${API}/health`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        DATABASE_URL: "sqlite:///./e2e.db",
        WEB_ORIGIN: WEB,
        PUBLIC_WEB_URL: WEB,
        DEMO_PASSWORD: PASSWORD,
        DEMO_MANAGER_EMAIL: "owner@demo-bistro.test",
        DEMO_SUPPLIER_EMAIL: "supplier@demo-bistro.test",
        GEMINI_API_KEY: "",
        GOOGLE_CLIENT_ID: "",
        APPROVAL_LINK_SECRET: "e2e-secret",
        CRON_SECRET: "e2e-cron",
      },
    },
    {
      command: process.env.CI ? "npm run start -- -p 3100" : "npx next dev -p 3100",
      url: `${WEB}/login`,
      timeout: 180_000,
      reuseExistingServer: false,
      env: { NEXT_PUBLIC_API_URL: API },
    },
  ],
});
