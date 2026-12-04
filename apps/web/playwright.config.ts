import { defineConfig } from "@playwright/test";
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";
const staticExport = process.env.BUGTRACE_E2E_STATIC === "1";
export default defineConfig({
  testDir: "./tests/e2e",
  workers: staticExport ? 1 : undefined,
  use: { baseURL: "http://127.0.0.1:3000", headless: true },
  webServer: [
    {
      command: staticExport
        ? `${python} -m http.server 3000 --bind 127.0.0.1 --directory apps/web/out`
        : "npm run dev",
      ...(staticExport ? { cwd: "../.." } : {}),
      url: "http://127.0.0.1:3000",
      reuseExistingServer: !staticExport,
    },
    {
      command: `${process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python"} -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`,
      cwd: "../..",
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: true,
      env: { BUGTRACE_DATA: ".bugtrace/e2e" },
    },
  ],
  projects: [
    { name: "chromium", use: { browserName: "chromium", channel: "msedge" } },
  ],
});
