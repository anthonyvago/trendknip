import { expect, type APIRequestContext, type Page } from '@playwright/test'

const backend = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}`
const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }

/** Skip the first start, and use Dutch whatever the computer speaks. */
export async function skipOnboarding(request: APIRequestContext) {
  const general = {
    language: 'nl',
    terms_accepted_at: '2026-12-30T10:00:00Z',
    onboarding_done: true,
  }
  const response = await request.put(`${backend}/api/settings`, { headers, data: { general } })
  expect(response.ok()).toBe(true)
}

export async function openProject(page: Page, title: string) {
  await page.goto('/#/projects')
  await page.getByRole('link', { name: title }).click()
  await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
  await expect(page.getByRole('list').first()).toBeVisible()
}
