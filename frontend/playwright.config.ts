import { defineConfig } from '@playwright/test'

/**
 * Interface tests against the real backend in development mode, with a temporary
 * data directory. Run with `npm run e2e`.
 */
// Lets several checkouts run these tests side by side.
const offset = Number(process.env.TK_PORT_OFFSET ?? 0)
const uiPort = 1420 + offset
const backendPort = 8737 + offset
export const home = process.env.TRENDKNIP_E2E_HOME ?? `${process.env.TMPDIR ?? '/tmp'}/trendknip-e2e-${offset}`

export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  globalSetup: './e2e/global-setup.ts',
  timeout: 60_000,
  use: { baseURL: `http://127.0.0.1:${uiPort}`, viewport: { width: 1280, height: 820 } },
  webServer: [
    {
      command: 'uv run --no-sync python tests/e2e_server.py',
      cwd: '../backend',
      // Answers 403 without a signature, which is enough to know it is up.
      url: `http://127.0.0.1:${backendPort}/media/none`,
      env: {
        TRENDKNIP_HOME: home,
        TRENDKNIP_DEV_PORT: String(backendPort),
        TRENDKNIP_DEV_UI_PORT: String(uiPort),
      },
      reuseExistingServer: false,
      stdout: 'ignore',
    },
    {
      command: `npm run dev -- --port ${uiPort}`,
      url: `http://127.0.0.1:${uiPort}`,
      env: { VITE_BACKEND_URL: `http://127.0.0.1:${backendPort}` },
      reuseExistingServer: false,
    },
  ],
})
