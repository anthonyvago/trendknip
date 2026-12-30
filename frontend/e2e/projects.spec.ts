import { expect, test, type Page } from '@playwright/test'

import { openProject, skipOnboarding } from './helpers'

test.beforeEach(({ request }) => skipOnboarding(request))

/** Answers the next file dialog, see api/bridge.ts. */
const chooseFile = (page: Page, path: string) =>
  page.once('dialog', (dialog) => void dialog.accept(path))

const row = (page: Page, title: string) => page.getByRole('listitem').filter({ hasText: title })

test('takes a video from file to clips', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, '/videos/Eerste gesprek.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()

  const dialog = page.getByRole('dialog', { name: 'Eerste gesprek' })
  chooseFile(page, '/videos/gesprek.srt')
  await dialog.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(dialog.getByText('Transcriberen is niet nodig')).toBeVisible()
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()

  await expect(page.getByRole('progressbar')).toBeVisible()
  await expect(page.locator('[aria-current="step"]')).toContainText('Kadreren')
  // The editor opens by itself when the analysis is done.
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible()

  await page.goto('/#/projects')
  await expect(row(page, 'Eerste gesprek')).toContainText('3 clips')
})

test('says what is wrong with a file and keeps working', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, '/videos/tekst.pdf')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(page.getByRole('alert')).toContainText('Kies een video')
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toBeEnabled()
})

test('accepts a dropped file', async ({ page }) => {
  await page.goto('/#/projects')
  await expect(page.getByRole('list')).toBeVisible()
  const transfer = await page.evaluateHandle(() => {
    const data = new DataTransfer()
    data.items.add(new File(['x'], 'Gesleept.mp4', { type: 'video/mp4' }))
    return data
  })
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
  chooseFile(page, '/videos/no-speech.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()

  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Andere video kiezen' })).toBeVisible()
  await page.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible()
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
  chooseFile(page, '/videos/Lang verhaal.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()
  await page.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByText('Je hebt het zoeken geannuleerd')).toBeVisible()
  await page.getByRole('button', { name: 'Verdergaan' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible()
})

test('deletes only after telling what disappears', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, '/videos/Weg ermee.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.keyboard.press('Escape')

  const remove = page.getByRole('button', { name: 'Weg ermee verwijderen' })
  await remove.click()
  await expect(page.getByRole('dialog')).toContainText('geëxporteerd, blijven staan')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(row(page, 'Weg ermee')).toBeVisible()

  await remove.click()
  await page.getByRole('button', { name: 'Video verwijderen' }).click()
  await expect(row(page, 'Weg ermee')).toHaveCount(0)
})

test('says what to do when there is nothing yet', async ({ page }) => {
  await page.route('**/api/sources', (route) => route.fulfill({ json: [] }))
  await page.goto('/#/projects')
  await expect(page.getByRole('heading', { name: 'Begin met een video' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toHaveCount(1)
})
