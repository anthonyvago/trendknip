import { readFileSync } from 'node:fs'

import { expect, test, type Page } from '@playwright/test'

import { chooseFile, filePath, openProject } from './helpers'

/** A real import and analysis, on a computer that may be busy. */
const ANALYSIS_MS = 40_000

const row = (page: Page, title: string) => page.getByRole('listitem').filter({ hasText: title })

test('takes a video from file to clips', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Eerste gesprek.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()

  const dialog = page.getByRole('dialog', { name: 'Eerste gesprek' })
  chooseFile(page, 'gesprek.srt')
  await dialog.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(dialog.getByText('Transcriberen is niet nodig')).toBeVisible()
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()

  await expect(page.getByRole('progressbar')).toBeVisible()
  await expect(page.locator('[aria-current="step"]')).toBeVisible()
  // The editor opens by itself when the analysis is done.
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })

  await page.goto('/#/projects')
  await expect(row(page, 'Eerste gesprek')).toContainText(/\d clips?/)
})

test('says what is wrong with a file and keeps working', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'gesprek.srt')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(page.getByRole('alert')).toContainText('Kies een video')
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toBeEnabled()
})

test('accepts a dropped file', async ({ page }) => {
  await page.goto('/#/projects')
  await expect(page.getByRole('list')).toBeVisible()
  const transfer = await page.evaluateHandle((video) => {
    const bytes = Uint8Array.from(atob(video), (letter) => letter.charCodeAt(0))
    const data = new DataTransfer()
    data.items.add(new File([bytes], 'Gesleept.mp4', { type: 'video/mp4' }))
    return data
  }, readFileSync(filePath('video.mp4')).toString('base64'))
  const heading = page.getByRole('heading', { level: 1 })
  await heading.dispatchEvent('dragover', { dataTransfer: transfer })
  await expect(page.getByText('Laat los om toe te voegen')).toBeVisible()
  await heading.dispatchEvent('drop', { dataTransfer: transfer })
  await expect(page.getByRole('dialog', { name: 'Gesleept' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(row(page, 'Gesleept')).toContainText('Klaar om highlights te zoeken')
})

test('explains a failure and continues where it stopped', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'no-speech.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()

  await expect(page.getByRole('alert')).toBeVisible({ timeout: ANALYSIS_MS })
  await expect(page.getByRole('link', { name: 'Andere video kiezen' })).toBeVisible()
  await page.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
})

test('points to the settings when the AI key is wrong', async ({ page }) => {
  await openProject(page, 'Lezing over luisteren')
  await expect(page.getByRole('link', { name: 'Naar instellingen' })).toHaveAttribute(
    'href',
    '#/settings/ai',
  )
})

test('cancels and resumes an analysis', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Lang verhaal.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()
  await page.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByText('Je hebt het zoeken geannuleerd')).toBeVisible({
    timeout: ANALYSIS_MS,
  })
  await page.getByRole('button', { name: 'Verdergaan' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
})

test('deletes only after telling what disappears', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Weg ermee.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toBeFocused()

  const remove = page.getByRole('button', { name: 'Weg ermee verwijderen' })
  await remove.click()
  await expect(page.getByRole('dialog')).toContainText('geëxporteerd, blijven staan')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(row(page, 'Weg ermee')).toBeVisible()
  await expect(remove).toBeFocused()

  await remove.click()
  await page.getByRole('button', { name: 'Video verwijderen' }).click()
  await expect(row(page, 'Weg ermee')).toHaveCount(0)
  // The button that opened the dialog is gone too.
  await expect(page.getByRole('main')).toBeFocused()
})

test('says what to do when there is nothing yet', async ({ page }) => {
  await page.route('**/api/sources', (route) => route.fulfill({ json: [] }))
  await page.goto('/#/projects')
  await expect(page.getByRole('heading', { name: 'Begin met een video' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toHaveCount(1)
})

test('asks before the text of a video goes to an AI service', async ({ page, request }) => {
  const backend = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}/api`
  const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }
  const put = (path: string, data: object) => request.put(`${backend}${path}`, { headers, data })
  await put('/settings/secrets/anthropic', { value: 'good-key' })
  await put('/settings', {
    active_provider: 'anthropic',
    providers: { anthropic: { model: 'm' } },
    general: { ai_notice_accepted: [] },
  })
  try {
    await page.goto('/#/projects')
    chooseFile(page, 'Lang verhaal.mp4')
    await page.getByRole('button', { name: 'Video toevoegen' }).click()
    const start = page
      .getByRole('dialog', { name: 'Lang verhaal' })
      .getByRole('button', { name: 'Highlights zoeken' })
    await start.click()

    const notice = page.getByRole('dialog', { name: 'De tekst van je video gaat naar buiten' })
    await notice.getByRole('button', { name: 'Annuleren' }).click()
    await expect(start).toBeFocused()
    await expect(page.getByRole('progressbar')).toHaveCount(0)

    await start.click()
    await notice.getByRole('button', { name: 'Begrepen' }).click()
    await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
      timeout: ANALYSIS_MS,
    })
  } finally {
    await put('/settings', { active_provider: 'quick' })
  }
})
