import { expect, test, type Page } from '@playwright/test'

import { callApi } from './backend'
import { openProject } from './helpers'

const EXPORT_MS = 120_000

const list = (page: Page) => page.getByRole('list', { name: 'Clips, de beste eerst' })
const statuses = (page: Page, status: string) => list(page).getByText(status, { exact: true })
const batch = (page: Page) => page.getByRole('region', { name: 'Goedgekeurde clips exporteren' })

test.beforeEach(async ({ request }) => {
  await callApi(request, 'DELETE', '/test/projects')
  await callApi(request, 'POST', '/test/projects/batch')
})
test.afterEach(({ request }) => callApi(request, 'DELETE', '/test/projects'))

test('approves and rejects several clips at once, as one step to undo', async ({ page }) => {
  await openProject(page, 'Vier clips')
  await expect(statuses(page, 'Nieuw')).toHaveCount(4)

  // With the mouse: a range, and single clips.
  await list(page).getByRole('button', { name: 'Deel 1' }).click()
  await list(page).getByRole('button', { name: 'Deel 3' }).click({ modifiers: ['Shift'] })
  await expect(page.getByText('3 clips geselecteerd')).toBeVisible()
  await page.getByRole('checkbox', { name: 'Deel 2 selecteren' }).click()
  await expect(page.getByText('2 clips geselecteerd')).toBeVisible()
  await page.getByRole('button', { name: 'Selectie goedkeuren' }).click()
  await expect(statuses(page, 'Goedgekeurd')).toHaveCount(2)
  await expect(page.getByText('geselecteerd')).toHaveCount(0)

  // With the keyboard.
  await page.keyboard.press('Control+a')
  await expect(page.getByText('4 clips geselecteerd')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByText('geselecteerd')).toHaveCount(0)
  await list(page).getByRole('button', { name: 'Deel 1' }).click()
  await page.keyboard.press('Shift+ArrowDown')
  await expect(page.getByText('2 clips geselecteerd')).toBeVisible()
  await page.keyboard.press('x')
  await expect(statuses(page, 'Afgewezen')).toHaveCount(2)

  await page.keyboard.press('Control+z')
  await expect(statuses(page, 'Afgewezen')).toHaveCount(0)
  await expect(statuses(page, 'Goedgekeurd')).toHaveCount(2)
  await page.keyboard.press('Control+z')
  await expect(statuses(page, 'Nieuw')).toHaveCount(4)
})

test('exports all approved clips, goes on after a failure, and skips what is ready', async ({
  page,
}) => {
  test.setTimeout(2 * EXPORT_MS)
  await openProject(page, 'Vier clips')
  await page.keyboard.press('Control+a')
  await page.keyboard.press('a')
  // Asked right away, so before the approvals are saved.
  await batch(page).getByRole('button', { name: 'Alle goedgekeurde clips exporteren (4)' }).click()
  await expect(batch(page).getByText(/^Clip \d van 4 wordt geëxporteerd/)).toBeVisible()
  await expect(batch(page).getByRole('progressbar')).toBeVisible()

  await expect(batch(page).getByText('3 van 4 clips geëxporteerd.')).toBeVisible({
    timeout: EXPORT_MS,
  })
  await expect(batch(page).getByText(/^Deel 3: /)).toBeVisible()
  await expect(batch(page).getByRole('button', { name: 'Toon in map' })).toBeVisible()
  await expect(statuses(page, 'Geëxporteerd')).toHaveCount(3)

  // Only the failed one is left.
  await batch(page).getByRole('button', { name: 'Alle goedgekeurde clips exporteren (1)' }).click()
  await expect(batch(page).getByText('0 van 1 clip geëxporteerd.')).toBeVisible({
    timeout: EXPORT_MS,
  })
  await expect(batch(page).getByText('3 clips waren al geëxporteerd')).toBeVisible()
})

test('cancels everything, and gives one message elsewhere in the app', async ({ page }) => {
  test.setTimeout(2 * EXPORT_MS)
  await openProject(page, 'Vier clips')
  await page.keyboard.press('Control+a')
  await page.keyboard.press('a')
  const start = batch(page).getByRole('button', { name: /^Alle goedgekeurde clips exporteren/ })
  await start.click()
  await batch(page).getByRole('button', { name: 'Alles annuleren' }).click()
  await expect(batch(page).getByText(/^\d van 4 clips geëxporteerd\./)).toBeVisible()
  await expect(batch(page).getByRole('progressbar')).toHaveCount(0)

  await start.click()
  await expect(batch(page).getByRole('progressbar')).toBeVisible()
  const menu = page.getByRole('navigation')
  await menu.getByRole('link', { name: 'Instellingen' }).click()
  await expect(menu.getByRole('status')).toContainText(/van \d clips? geëxporteerd/, {
    timeout: EXPORT_MS,
  })
  await expect(menu.getByText('1 ding klaar')).toBeAttached()
})
