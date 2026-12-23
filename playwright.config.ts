import path from "node:path";
import { defineConfig } from "@playwright/test";

const e2eDbPath = path.join(import.meta.dirname, "e2e", "test.db");

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  use: { baseURL: "http://localhost:5183" },
  webServer: [
    {
      command:
        "node scripts/reset-e2e-db.mjs && uv run -m uvicorn backend.main:app --port 8010",
      url: "http://127.0.0.1:8010/api/health",
      env: { ...process.env, DATABASE_PATH: e2eDbPath },
      reuseExistingServer: false,
    },
    {
      command: "npx vite dashboard --port 5183 --strictPort",
      url: "http://localhost:5183",
      env: { ...process.env, VITE_API_TARGET: "http://127.0.0.1:8010" },
      reuseExistingServer: false,
    },
  ],
});
