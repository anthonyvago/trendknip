import type { Page } from '@playwright/test'

const port = 8737 + Number(process.env.TK_PORT_OFFSET ?? 0)

/** Call the test server directly, next to what the screen does. */
export async function api<T = void>(
  page: Page,
  method: string,
  path: string,
  data?: unknown,
): Promise<T> {
  const response = await page.request.fetch(`http://127.0.0.1:${port}/api${path}`, {
    method,
    data,
    headers: { 'X-TrendKnip-Token': 'dev-token-not-secret' },
  })
  if (!response.ok()) throw new Error(`${method} ${path}: ${response.status()}`)
  return (response.status() === 204 ? undefined : await response.json()) as T
}
