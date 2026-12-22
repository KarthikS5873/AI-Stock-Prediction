import { defineConfig } from "@playwright/test";
const trained = process.env.E2E_TRAINED === "1";
export default defineConfig({
  testDir: "e2e",
  timeout: 120000,
  use: { baseURL: "http://127.0.0.1:5187", channel: "chrome" },
  webServer: [
    {
      command:
        "..\\.venv\\Scripts\\python.exe -m uvicorn main:app --app-dir ../backend --port 5188",
      env: {
        DATABASE_URL: "sqlite:///e2e.db",
        SUPABASE_URL: "",
        MODEL_DIR: trained ? "../backend/artifacts" : "test-results/models",
        OMP_NUM_THREADS: "2",
        FOLIO_REFRESH: "0",
        FOLIO_SUPABASE: "0",
      },
      url: "http://127.0.0.1:5188/api/v1/health",
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5187",
      env: {
        FOLIO_API_PROXY: "http://127.0.0.1:5188",
        VITE_SUPABASE_URL: "http://127.0.0.1:5187",
        VITE_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test",
      },
      url: "http://127.0.0.1:5187",
    },
  ],
});
