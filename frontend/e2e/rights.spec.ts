import { expect, test, type Page } from '@playwright/test'

import { fakeThumbnails } from './thumbnails'

test.use({ locale: 'nl-NL' })

const ESTIMATE = {
  duration_s: 15_120,
  estimated_bytes: 6.2e9,
  free_bytes: 120e9,
  needs_confirmation: true,
}

interface StartBody {
  source_id: string
  confirm_large: boolean
}

/** Play the job queue: a real analysis needs speech models. */
async function fakeJobs(page: Page, answer: (body: StartBody) => object | void) {
  const started: StartBody[] = []
  await page.route('**/api/jobs', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*' }
    if (route.request().method() !== 'POST') return route.fulfill({ headers, json: [] })
    const body = route.request().postDataJSON() as StartBody
    started.push(body)
    const error = answer(body)
    await route.fulfill(
      error
        ? { status: 409, headers, json: { detail: { message: '', ...error } } }
        : { status: 201, headers, json: { id: 'job-1', error_code: null, source: null } },
    )
  })
  return started
}

async function setImportModule(page: Page, on: boolean) {
  await page.route('**/api/settings', async (route) => {
    const response = await route.fetch()
    const settings = await response.json()
    settings.imports.youtube_enabled = on
    settings.imports.youtube_consent_at = on ? '2026-12-30T12:00:00Z' : null
    await route.fulfill({ response, json: settings })
  })
}

/** The second video of the made-up feed has a Creative Commons licence, the first does not. */
async function openVideo(page: Page, index: number) {
  await fakeThumbnails(page)
  await page.goto('/')
  await page.getByRole('article').nth(index).getByRole('link').click()
  await expect(page.getByRole('heading', { name: 'Clips maken van deze video' })).toBeVisible()
}
const start = (page: Page) => page.getByRole('button', { name: 'Highlights zoeken' })

test('starts only after a rights choice, then goes to the project', async ({ page }) => {
  await setImportModule(page, true)
  const started = await fakeJobs(page, () => undefined)
  await openVideo(page, 0)
  await expect(page.getByText(/18:42, ongeveer 337 MB/)).toBeVisible()
  await expect(start(page)).toBeDisabled()
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  await expect(page).toHaveURL(/#\/projects\/job-1$/)
  expect(started).toEqual([{ source_id: expect.any(String), confirm_large: false }])
})

test('asks for a note with permission, and blocks without a right', async ({ page }) => {
  await fakeJobs(page, () => undefined)
  await openVideo(page, 0)
  await expect(page.getByLabel('De video is Creative Commons')).toBeDisabled()
  await page.getByLabel('Geen recht').check()
  await expect(start(page)).toBeDisabled()
  await expect(page.getByText(/zoekt de app geen highlights/)).toBeVisible()

  await page.getByLabel('Ik heb toestemming').check()
  await expect(start(page)).toBeDisabled()
  await page.getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 12 december')
  await expect(start(page)).toBeEnabled()
})

test('shows the credit of a Creative Commons video', async ({ page }) => {
  await fakeJobs(page, () => undefined)
  await openVideo(page, 1)
  await page.getByLabel('De video is Creative Commons').check()
  await expect(page.getByText(/Waterwerken \| https:.* \| CC BY/)).toBeVisible()
  await expect(start(page)).toBeEnabled()
})

test('asks for the file when the import module is off, and keeps the choice', async ({ page }) => {
  let hasFile = false
  await fakeJobs(page, () => (hasFile ? undefined : { code: 'file_required' }))
  await page.route('**/api/sources/*/file', (route) => {
    hasFile = route.request().postDataJSON().path.endsWith('.mp4')
    return route.continue()
  })
  await openVideo(page, 0)
  await expect(page.getByRole('link', { name: 'Over de importmodule' })).toBeVisible()

  // The user closes the dialog first, then tries again.
  page.once('dialog', (dialog) => dialog.dismiss())
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  await expect(page.getByText(/Je keuze en de gegevens van de video zijn bewaard/)).toBeVisible()

  page.once('dialog', (dialog) => dialog.accept('/videos/notes.txt'))
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(page.getByRole('alert')).toBeVisible()

  page.once('dialog', (dialog) => dialog.accept('/videos/moestuin.mp4'))
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(page).toHaveURL(/#\/projects\/job-1$/)
})

test('asks once more before a large download', async ({ page }) => {
  await setImportModule(page, true)
  const started = await fakeJobs(page, ({ confirm_large }) =>
    confirm_large ? undefined : { code: 'confirm_large', ...ESTIMATE },
  )
  await openVideo(page, 0)
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('4:12:00')
  await expect(dialog).toContainText('6,2 GB')
  await dialog.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByLabel('Het is mijn eigen video')).toBeChecked()
  await start(page).click()
  await dialog.getByRole('button', { name: 'Toch ophalen' }).click()
  await expect(page).toHaveURL(/#\/projects\/job-1$/)
  expect(started.map(({ confirm_large }) => confirm_large)).toEqual([false, false, true])
})
