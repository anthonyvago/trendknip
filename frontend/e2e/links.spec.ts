import { createHash } from 'node:crypto'

import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

import { callApi, projectSources, saveSettings, setYoutubeKey } from './backend'
import { chooseFile } from './helpers'

/*
 * From a pasted link to clips, with the real routes, queue, and importer. Only yt-dlp
 * is an imitation: backend/tests/fake_ytdlp says what happens per link.
 */
test.use({ locale: 'nl-NL' })

const ANALYSIS_MS = 40_000
const SITE = 'https://videos.example.com'

const setImportModule = (request: APIRequestContext, on: boolean) =>
  saveSettings(request, {
    imports: { youtube_enabled: on, youtube_consent_at: on ? '2026-12-31T12:00:00Z' : null },
  })
test.beforeEach(({ request }) => setImportModule(request, true))
test.afterAll(({ request }) => setImportModule(request, false))

/** Ids are made the same way in fake_youtube.py. */
const youtubeId = (title: string) => createHash('sha256').update(title).digest('hex').slice(0, 11)

const dialog = (page: Page) => page.getByRole('dialog', { name: 'Clips maken van een link' })
const field = (page: Page) => dialog(page).getByLabel('Link van de video')
const start = (page: Page) => dialog(page).getByRole('button', { name: 'Highlights zoeken' })
const expectClips = (page: Page) =>
  expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({ timeout: ANALYSIS_MS })

async function openDialog(page: Page) {
  await page.goto('/#/projects')
  await page.getByRole('button', { name: 'Link plakken' }).click()
  await expect(field(page)).toBeFocused()
}

async function lookUp(page: Page, link: string) {
  await openDialog(page)
  await field(page).fill(link)
  await page.keyboard.press('Enter')
}

/** What the browser does after Ctrl+V or Cmd+V. */
const paste = (page: Page, text: string) =>
  page.evaluate((value) => {
    const clipboardData = new DataTransfer()
    clipboardData.setData('text/plain', value)
    const event = new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true })
    document.activeElement!.dispatchEvent(event)
  }, text)

test('a video of another website goes from link to clips', async ({ page }) => {
  await lookUp(page, `${SITE}/watch/interview`)
  await expect(dialog(page).getByRole('heading', { level: 3 })).toBeFocused()
  await expect(dialog(page)).toContainText('Example Studio')
  await expect(dialog(page)).toContainText('De voorwaarden van die website gelden ook voor jou')
  await expect(dialog(page).getByText('Alles blijft op deze computer.')).toBeVisible()

  // Without a choice of rights nothing starts.
  await expect(start(page)).toBeDisabled()
  await dialog(page).getByLabel('Geen recht').check()
  await expect(start(page)).toBeDisabled()
  await dialog(page).getByLabel('Ik heb toestemming').check()
  await dialog(page).getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 3 mei')
  await start(page).click()
  await expect(page.locator('[aria-current="step"]')).toContainText('Downloaden')
  await expectClips(page)

  // The same link again points to that project.
  const project = page.url()
  await lookUp(page, `${SITE}/watch/interview`)
  await expect(dialog(page)).toContainText('Je hebt al een project van deze video.')
  await dialog(page).getByRole('link', { name: 'Project openen' }).click()
  await expectClips(page)
  expect(page.url()).toBe(project)
})

test('a YouTube link needs no key, in any usual form', async ({ page, request }) => {
  await setYoutubeKey(request, null)
  try {
    await page.goto('/#/discover')
    await page.getByRole('button', { name: 'Link plakken' }).first().click()
    const id = youtubeId('Zo reken je een eerlijk uurtarief uit 3')
    await field(page).fill(`youtu.be/${id}?si=abc&t=30`)
    await page.keyboard.press('Enter')
    await expect(dialog(page).getByRole('heading', { level: 3 })).toContainText('eerlijk uurtarief')
    await expect(dialog(page)).not.toContainText('voorwaarden van die website')
    await dialog(page).getByLabel('Het is mijn eigen video').check()
    await start(page).click()
    await expectClips(page)
  } finally {
    await setYoutubeKey(request)
  }
})

test('pasting a link on the projects screen opens the dialog, but not while typing', async ({
  page,
}) => {
  await page.goto('/#/projects')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await paste(page, 'no link at all')
  await expect(dialog(page)).toHaveCount(0)
  await paste(page, ` ${SITE}/watch/interview\n`)
  await expect(field(page)).toHaveValue(`${SITE}/watch/interview`)
  await expect(field(page)).toBeFocused()

  // In a field, pasting is just pasting: the link that is there does not change by itself.
  await paste(page, `${SITE}/watch/other`)
  await expect(field(page)).toHaveValue(`${SITE}/watch/interview`)
  await page.keyboard.press('Escape')
  await expect(dialog(page)).toHaveCount(0)
  await expect(page).toHaveURL(/#\/projects$/)
})

test('explains a playlist and a private address, without offering a file', async ({ page }) => {
  await lookUp(page, `${SITE}/list/1`)
  await expect(page.getByRole('alert')).toContainText('Open één video en kopieer die link')
  await field(page).fill('http://127.0.0.1:8080/video')
  await expect(page.getByRole('alert')).toHaveCount(0)
  await page.keyboard.press('Enter')
  await expect(page.getByRole('alert')).toContainText('geen link naar een video op internet')
  await expect(page.getByRole('button', { name: 'Bestand kiezen' })).toHaveCount(0)
})

test('turns the module on in the same dialog and keeps the link', async ({ page, request }) => {
  await setImportModule(request, false)
  await lookUp(page, `${SITE}/watch/interview`)
  await expect(dialog(page)).toContainText('Deze functie heeft die toestemming niet')
  await expect(dialog(page)).toContainText('Dan gelden de voorwaarden van die website')
  await dialog(page).getByRole('button', { name: 'Ik begrijp het, zet aan' }).click()
  await expect(dialog(page)).toContainText('Example Studio')
})

test('after a refusal of the lookup an own file does the same', async ({ page, request }) => {
  await lookUp(page, `${SITE}/watch/refused`)
  await expect(page.getByRole('alert')).toContainText('Deze website geeft de video niet vrij')
  chooseFile(page, 'Eerste gesprek.mp4')
  await dialog(page).getByRole('button', { name: 'Bestand kiezen' }).click()
  await dialog(page).getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  await expectClips(page)
  // Other tests expect only one project with this name.
  const [newest] = await projectSources(request)
  expect(newest!.title).toBe('Eerste gesprek')
  await callApi(request, 'DELETE', `/sources/${newest!.id}`)
})

test('after a refusal of the download, a file continues the same project', async ({ page }) => {
  await lookUp(page, `${SITE}/watch/late-refusal`)
  await dialog(page).getByLabel('Ik heb toestemming').check()
  await dialog(page).getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 4 mei')
  await start(page).click()
  await expect(page.getByRole('alert')).toContainText('Deze website geeft de video niet vrij')
  const project = page.url()
  chooseFile(page, 'Eerste gesprek.mp4')
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expectClips(page)
  expect(page.url().split('?')[0]).toBe(project)
  await expect(page.getByText('Toestemming: Mail van 4 mei')).toBeVisible()
})

test('a visit to the settings does not lose the link or the choice', async ({ page, request }) => {
  const before = (await projectSources(request)).length
  await lookUp(page, `${SITE}/watch/late-refusal?again`)
  await dialog(page).getByLabel('Ik heb toestemming').check()
  await dialog(page).getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 5 mei')
  await dialog(page).getByRole('link', { name: 'Andere manier kiezen' }).click()
  await page.getByRole('link', { name: 'Terug', exact: false }).first().click()
  await expect(dialog(page).getByLabel('Waar blijkt de toestemming uit?')).toHaveValue(
    'Mail van 5 mei',
  )
  // Looking up alone does not make a project.
  expect(await projectSources(request)).toHaveLength(before)
})

test('shows the credit of a Creative Commons video as it is stored', async ({ page }) => {
  await lookUp(page, `${SITE}/watch/free`)
  await dialog(page).getByLabel('De video is Creative Commons').check()
  const shown = await dialog(page).getByText(/^".*" \| .*CC/).innerText()
  await start(page).click()
  await expect(page.getByRole('region', { name: 'Bronvermelding' })).toContainText(shown)
  await expectClips(page)
})
