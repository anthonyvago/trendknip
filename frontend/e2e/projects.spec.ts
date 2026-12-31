import { readFileSync } from 'node:fs'

import { expect, test, type Page } from '@playwright/test'

import { projectSources, saveSettings, setKey, startJob } from './backend'
import { chooseFile, filePath, openProject } from './helpers'

/** A real import and analysis, on a computer that may be busy. */
const ANALYSIS_MS = 40_000

const chooseOwn = (page: Page) => page.getByLabel('Het is mijn eigen video').check()

const row = (page: Page, title: string) => page.getByRole('listitem').filter({ hasText: title })

test('takes a video from file to clips', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Eerste gesprek.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()

  const dialog = page.getByRole('dialog', { name: 'Eerste gesprek' })
  chooseFile(page, 'gesprek.srt')
  await dialog.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(dialog.getByText('Transcriberen is niet nodig')).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Highlights zoeken' })).toBeDisabled()
  await expect(dialog.getByLabel('De video is Creative Commons')).toHaveCount(0)
  await chooseOwn(page)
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
  await chooseOwn(page)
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
  await chooseOwn(page)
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
  await setKey(request, 'anthropic', 'good-key')
  await saveSettings(request, {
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
    await chooseOwn(page)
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
    await saveSettings(request, { active_provider: 'quick' })
    await setKey(request, 'anthropic', null)
  }
})

test('asks for the rights of a project that has none, also through the API', async ({
  page,
  request,
}) => {
  const title = 'Lezing over luisteren'
  const source = (await projectSources(request)).find((item) => item.title === title)!
  const refused = await startJob(request, source.id)
  expect(refused.status()).toBe(409)
  expect(await refused.json()).toMatchObject({ detail: { code: 'rights_required' } })

  await openProject(page, title)
  await page.getByRole('button', { name: 'Opnieuw proberen' }).click()
  const dialog = page.getByRole('dialog')
  await chooseOwn(page)
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
})

test('keeps clips without their video, and works again with the file', async ({ page }) => {
  await page.goto('/#/projects')
  await expect(row(page, 'Gesprek met de boswachter')).toContainText('Videobestand opgeruimd')
  await openProject(page, 'Gesprek met de boswachter')
  const missing = page.getByRole('region', { name: 'Het videobestand is opgeruimd' })
  await expect(missing).toBeVisible()
  await expect(page.getByRole('region', { name: 'Bronvermelding' })).toContainText(
    'Boswachter Noor',
  )
  await expect(page.getByRole('region', { name: 'Transcript' })).toContainText('vijftig')
  await expect(page.getByRole('alert')).toHaveCount(0)
  await page.getByRole('button', { name: 'Goedkeuren' }).click()
  await expect(page.getByRole('button', { name: 'Clip exporteren' })).toBeDisabled()

  chooseFile(page, 'Te kort.mp4')
  await missing.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(missing.getByRole('alert')).toContainText('andere lengte')

  chooseFile(page, 'Eerste gesprek.mp4')
  await missing.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(page.getByRole('region', { name: 'Voorbeeld van de clip' })).toBeVisible()
  const exportButton = page.getByRole('button', { name: 'Clip exporteren' })
  await expect(exportButton).toBeEnabled()
  // What was changed without the video is saved like anything else.
  await expect(page.getByText('Opgeslagen', { exact: true })).toBeVisible()
  await page.reload()
  await expect(exportButton).toBeEnabled()
})
