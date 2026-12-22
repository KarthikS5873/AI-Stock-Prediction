import { defineConfig } from "@playwright/test";
const trained = process.env.E2E_TRAINED === "1";
export default defineConfig({
  testDir: "e2e",
  timeout: 120000,
  use: { baseURL: "http://127.0.0.1:5187", channel: "chrome" },
  webServer: [
    {
      command:
        "..\\.venv\\Scripts\\python.exe -m uvicorn main:app --app-dir ../backend --port 8000",
      env: {
        DATABASE_URL: "sqlite:///e2e.db",
        SUPABASE_URL: "",
        MODEL_DIR: trained ? "../backend/artifacts" : "test-results/models",
        OMP_NUM_THREADS: "2",
        FOLIO_REFRESH: "0",
      },
      url: "http://127.0.0.1:8000/api/v1/health",
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5187",
      url: "http://127.0.0.1:5187",
    },
  ],
});
