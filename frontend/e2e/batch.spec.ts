import { expect, test, type Page } from '@playwright/test'

import type { Clip } from '../src/api/clips'
import { callApi } from './backend'
import { drawLogo, openProject, unfold } from './helpers'

const EXPORT_MS = 120_000

const list = (page: Page) => page.getByRole('list', { name: 'Clips, de beste eerst' })
const statuses = (page: Page, status: string) => list(page).getByText(status, { exact: true })
const batch = (page: Page) => page.getByRole('region', { name: 'Goedgekeurde clips exporteren' })

test.beforeEach(async ({ request }) => {
  await callApi(request, 'DELETE', '/test/projects')
  await callApi(request, 'POST', '/test/projects/batch')
})
test.afterEach(async ({ request }) => {
  await callApi(request, 'DELETE', '/test/projects')
  await callApi(request, 'DELETE', '/branding/logo')
})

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

  // The boxes select a range with Shift too.
  await page.getByRole('checkbox', { name: 'Deel 2 selecteren' }).click()
  await page.getByRole('checkbox', { name: 'Deel 4 selecteren' }).click({ modifiers: ['Shift'] })
  await expect(page.getByText('3 clips geselecteerd')).toBeVisible()
  await expect(page.getByRole('checkbox', { name: 'Deel 3 selecteren' })).toBeChecked()
  await expect(page.getByRole('checkbox', { name: 'Deel 4 selecteren' })).toBeChecked()
  await page.getByRole('button', { name: 'Selectie opheffen' }).click()
  await expect(page.getByText('geselecteerd')).toHaveCount(0)

  // With the keyboard.
  await page.keyboard.press('Control+a')
  await expect(page.getByText('4 clips geselecteerd')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByText('geselecteerd')).toHaveCount(0)
  const first = list(page).getByRole('button', { name: 'Deel 1' })
  await first.click()
  await expect(first).toHaveAttribute('aria-current', 'true')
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

  // In a narrow window the parts stand below each other, without covering one another.
  await page.setViewportSize({ width: 480, height: 640 })
  const again = page.getByRole('button', { name: 'Opnieuw highlights zoeken' })
  const player = page.getByRole('region', { name: 'Voorbeeld van de clip' })
  const [above, below] = [(await again.boundingBox())!, (await player.boundingBox())!]
  expect(above.y + above.height).toBeLessThan(below.y)
  await page.setViewportSize({ width: 1280, height: 720 })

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

test('pauses, logo, and title go along in a batch, and only a changed clip runs again', async ({
  page,
  request,
}) => {
  test.setTimeout(3 * EXPORT_MS)
  await page.goto('/#/projects')
  const { file } = await drawLogo(page, 'batch', 300, 150)
  await callApi(request, 'POST', '/branding/logo', { path: file })
  await openProject(page, 'Vier clips')
  const preview = page.getByRole('region', { name: 'Voorbeeld van de clip' })
  const section = (name: string) => page.getByRole('region', { name })

  await list(page).getByRole('button', { name: 'Deel 1' }).click()
  await unfold(page, 'Pauzes')
  await section('Pauzes').getByText('Alle weg').click()
  await unfold(page, 'Logo en tekst in beeld')
  await expect(section('Logo en tekst in beeld').getByRole('switch')).toBeChecked()
  await section('Logo en tekst in beeld').getByText('Hele clip').click()
  await section('Logo en tekst in beeld').getByRole('textbox').fill('Kijk mee')
  await expect(preview.locator('[data-logo]')).toBeVisible()
  await expect(preview.getByText('KIJK', { exact: true }).first()).toBeVisible()

  for (const name of ['Deel 1', 'Deel 2', 'Deel 4']) {
    await page.getByRole('checkbox', { name: `${name} selecteren` }).check()
  }
  await page.getByRole('button', { name: 'Selectie goedkeuren' }).click()
  await batch(page).getByRole('button', { name: 'Alle goedgekeurde clips exporteren (3)' }).click()
  await expect(batch(page).getByText('3 van 3 clips geëxporteerd.')).toBeVisible({
    timeout: EXPORT_MS,
  })
  await expect(statuses(page, 'Geëxporteerd')).toHaveCount(3)
  await expect(batch(page).getByRole('button', { name: /^Alle goedgekeurde/ })).toHaveCount(0)

  await list(page).getByRole('button', { name: 'Deel 2' }).click()
  await section('Pauzes').getByText('Alle weg').click()
  await expect(statuses(page, 'Aangepast na export')).toHaveCount(1)
  await batch(page).getByRole('button', { name: 'Alle goedgekeurde clips exporteren (1)' }).click()
  await expect(batch(page).getByText('1 van 1 clip geëxporteerd.')).toBeVisible({
    timeout: EXPORT_MS,
  })
  await expect(batch(page).getByText('2 clips waren al geëxporteerd')).toBeVisible()
  await expect(statuses(page, 'Geëxporteerd')).toHaveCount(3)

  // What was exported, and what was saved.
  const [job] = (await callApi<{ id: string; source: { title: string } }[]>(request, 'GET', '/jobs'))
    .filter(({ source }) => source.title === 'Vier clips')
  const clips = await callApi<Clip[]>(request, 'GET', `/jobs/${job!.id}/clips`)
  expect(clips.map((clip) => clip.exports.length)).toEqual([1, 2, 0, 1])
  expect(clips.map((clip) => clip.pauses)).toEqual(['all', 'all', 'keep', 'keep'])
  expect(clips[0]!.title_card).toEqual({ show: 'always', text: 'Kijk mee' })
  expect(clips[0]!.duration_s).toBeLessThan(clips[0]!.end_s - clips[0]!.start_s)

  // Another logo setting changes every clip that has it.
  await callApi(request, 'DELETE', '/branding/logo')
  await page.reload()
  await expect(statuses(page, 'Aangepast na export')).toHaveCount(3)
})
