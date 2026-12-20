import { defineConfig } from '@playwright/test';

// On a clean machine the backend is started by docker compose; for local
// verification set PW_BACKEND_CMD to the interpreter that has FastAPI installed.
const backendCmd = process.env.PW_BACKEND_CMD
  || 'python -m uvicorn app.main:app --host 127.0.0.1 --port 8000';

export default defineConfig({
  testDir: './tests',
  timeout: 90_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: {
    baseURL: 'http://127.0.0.1:5173',
    viewport: { width: 390, height: 844 },
    trace: 'retain-on-failure',
  },
  projects: [{
    name: 'chromium',
    use: {
      browserName: 'chromium',
      launchOptions: process.env.PW_CHROMIUM_PATH
        ? { executablePath: process.env.PW_CHROMIUM_PATH }
        : {},
    },
  }],
  webServer: [
    {
      command: backendCmd,
      url: 'http://127.0.0.1:8000/healthz',
      cwd: 'backend',
      reuseExistingServer: true,
      timeout: 60_000,
    },
    {
      command: 'npm run dev',
      url: 'http://127.0.0.1:5173',
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
