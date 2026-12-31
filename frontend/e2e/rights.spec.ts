import { createHash } from 'node:crypto'

import { expect, test, type APIRequestContext, type Dialog, type Page } from '@playwright/test'

import { projectSources, saveSettings, setKey } from './backend'
import { chooseFile } from './helpers'
import { fakeThumbnails } from './thumbnails'

/*
 * From a video in the feed to clips, with the real routes, queue, and importer. Only
 * yt-dlp is an imitation: backend/tests/e2e_import.py says what happens per title.
 */
test.use({ locale: 'nl-NL' })

const ANALYSIS_MS = 40_000

const setImportModule = (request: APIRequestContext, on: boolean) =>
  saveSettings(request, {
    imports: { youtube_enabled: on, youtube_consent_at: on ? '2026-12-30T12:00:00Z' : null },
  })

test.beforeEach(({ request }) => setImportModule(request, true))
test.afterAll(({ request }) => setImportModule(request, false))

async function openVideo(page: Page, title: string) {
  await fakeThumbnails(page)
  await page.goto('/')
  await page.getByRole('article').getByRole('link', { name: title }).first().click()
  await expect(page.getByRole('heading', { name: 'Clips maken van deze video' })).toBeVisible()
}

const start = (page: Page) => page.getByRole('button', { name: 'Highlights zoeken' })
const expectClips = (page: Page) =>
  expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({ timeout: ANALYSIS_MS })

async function startOwn(page: Page, title: string) {
  await openVideo(page, title)
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
}

test('own video: one click after the choice downloads it and finds highlights', async ({
  page,
}) => {
  await openVideo(page, 'Zo bouw je een moestuin')
  await expect(page.getByText(/18:42, ongeveer/)).toBeVisible()
  await expect(start(page)).toBeDisabled()
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  await expect(page.locator('[aria-current="step"]')).toContainText('Downloaden')
  await expectClips(page)
  await expect(page.locator('video')).toBeVisible()
  await expect(page.getByRole('region', { name: 'Bronvermelding' })).toHaveCount(0)
})

test('permission needs a note, and nothing starts without a right', async ({ page }) => {
  await openVideo(page, 'Ondernemen zonder personeel')
  await expect(page.getByLabel('De video is Creative Commons')).toBeDisabled()
  await page.getByLabel('Geen recht').check()
  await expect(start(page)).toBeDisabled()
  await expect(page.getByText(/maakt de app geen clips/)).toBeVisible()

  await page.getByLabel('Ik heb toestemming').check()
  await expect(start(page)).toBeDisabled()
  await page.getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 12 december')
  await start(page).click()
  await expect(page.getByRole('region', { name: 'Bronvermelding' })).toContainText(
    'Toestemming: Mail van 12 december',
  )
  await expectClips(page)

  const credit = page.getByRole('region', { name: 'Bronvermelding' })
  await credit.getByRole('button', { name: 'Invullen' }).click()
  await expect(credit.getByLabel('Naam of link van de maker')).toBeFocused()
  await page.keyboard.type('Video van Jip')
  await page.keyboard.press('Enter')
  await expect(credit).toContainText('Video van Jip')
  await expect(credit).toContainText('Toestemming: Mail van 12 december')
  await expect(credit.getByRole('button', { name: 'Wijzigen' })).toBeFocused()
})

test('no right leads to videos that can be used', async ({ page }) => {
  await openVideo(page, 'Ondernemen zonder personeel')
  await page.getByLabel('Geen recht').check()
  await page.getByRole('link', { name: 'Creative Commons-video’s' }).click()
  await expect(page.getByLabel('Licentie')).toHaveValue('creativeCommon')
  await expect(page.getByRole('article').first()).toContainText('Creative Commons')

  await openVideo(page, 'Ondernemen zonder personeel')
  await page.getByLabel('Geen recht').check()
  await page.getByRole('link', { name: 'Mijn eigen video’s' }).click()
  await expect(page.getByRole('button', { name: 'Mijn video’s', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true',
  )
})

test('a Creative Commons video brings its credit along', async ({ page }) => {
  await openVideo(page, 'Tomaten kweken in potten')
  await page.getByLabel('De video is Creative Commons').check()
  const credit = /Tomaten kweken in potten.* \| Groen Dichtbij \| https:.* \| CC BY/
  await expect(page.getByText(credit)).toBeVisible()
  await start(page).click()
  await expectClips(page)
  await expect(page.getByRole('region', { name: 'Bronvermelding' })).toContainText(credit)
})

test('after a refusal by YouTube, a chosen file continues the same project', async ({ page }) => {
  await startOwn(page, 'How lighthouses')
  await expect(page.getByRole('alert')).toContainText('YouTube geeft deze video niet vrij')
  const project = page.url()
  chooseFile(page, 'gesprek.srt')
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(page.getByRole('alert').nth(1)).toContainText('Kies een video')

  chooseFile(page, 'Eerste gesprek.mp4')
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expectClips(page)
  expect(page.url().split('?')[0]).toBe(project)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('How lighthouses')
})

test('with the module off the app asks for the file, and keeps the choice', async ({
  page,
  request,
}) => {
  await setImportModule(request, false)
  await openVideo(page, 'Zo reken je een eerlijk uurtarief uit')
  await expect(page.getByRole('link', { name: 'Over de importmodule' })).toBeVisible()

  // The explanation comes first. Only the button opens the file window.
  let windows = 0
  const count = (dialog: Dialog) => {
    windows++
    void dialog.dismiss()
  }
  page.on('dialog', count)
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  await expect(page.getByText(/Het originele bestand van je eigen video/)).toBeVisible()
  await expect(page.getByText('De app haalt zelf geen video’s op, want dat staat uit.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Bestand kiezen' })).toBeFocused()
  expect(windows).toBe(0)
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect.poll(() => windows).toBe(1)
  await expect(page.getByRole('button', { name: 'Bestand kiezen' })).toBeEnabled()

  // Another right after all: the text about the file follows it.
  await page.getByRole('button', { name: 'Recht opnieuw kiezen' }).click()
  await expect(page.getByLabel('Het is mijn eigen video')).toBeFocused()
  await page.getByLabel('Ik heb toestemming').check()
  await page.getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 6 mei')
  await start(page).click()
  await expect(page.getByText(/Het bestand dat je van de maker kreeg/)).toBeVisible()

  // The way to the settings comes back to this video.
  await page.getByRole('link', { name: 'Over de importmodule' }).click()
  await page.getByRole('link', { name: 'Terug naar de video' }).click()
  await expect(page.getByLabel('Ik heb toestemming')).toBeChecked()
  await start(page).click()
  await expect(page.getByText(/Je keuze en de gegevens van de video zijn bewaard/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Bestand kiezen' })).toBeEnabled()
  expect(windows).toBe(1)

  page.off('dialog', count)
  chooseFile(page, 'Eerste gesprek.mp4')
  await page.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expectClips(page)
})

test('asks once more before a download of hours', async ({ page }) => {
  // The last video of the feed. Its id is made the same way in fake_youtube.py.
  const title = 'Een speelfilm uit 1931 & <b>hoe</b> die is hersteld 7'
  const id = createHash('sha256').update(title).digest('hex').slice(0, 11)
  await fakeThumbnails(page)
  await page.goto(`/#/discover/${id}`)
  await page.getByLabel('Het is mijn eigen video').check()
  await start(page).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('4:12:00')
  await dialog.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByLabel('Het is mijn eigen video')).toBeChecked()

  await start(page).click()
  await dialog.getByRole('button', { name: 'Toch ophalen' }).click()
  await expectClips(page)
})

test('asks again when the download turns out larger than expected', async ({ page }) => {
  await startOwn(page, 'Brood bakken met zuurdesem')
  await expect(page.getByRole('alert')).toContainText('Dit is een grote video')
  const first = page.url()
  await page.getByRole('button', { name: 'Grootte bekijken' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Toch ophalen' }).click()
  await expectClips(page)
  // A confirmed download is a new job.
  expect(page.url()).not.toBe(first)
})

test('a download can be cancelled, and the project stays', async ({ page }) => {
  await startOwn(page, 'Interview met een vuurtorenwachter')
  await expect(page.locator('[aria-current="step"]')).toContainText('Downloaden')
  await page.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByText('Je hebt het zoeken geannuleerd')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByRole('button', { name: 'Verdergaan' })).toBeEnabled()
})

test('says where the text goes before the click, and what costs money', async ({
  page,
  request,
}) => {
  await openVideo(page, 'Compost maken')
  await expect(page.getByText('Alles blijft op deze computer.')).toBeVisible()
  try {
    await saveSettings(request, {
      active_provider: 'anthropic',
      providers: { anthropic: { model: 'model-x' } },
    })
    await page.reload()
    await expect(page.getByText('Claude van Anthropic (model-x)')).toBeVisible()
    await expect(page.getByText('De tekst van de video gaat naar Anthropic.')).toBeVisible()
    await expect(page.getByText(/^Dit kost geld/)).toBeVisible()
    await page.getByRole('link', { name: 'Andere manier kiezen' }).click()
    await expect(page).toHaveURL(/settings\/ai$/)
  } finally {
    await saveSettings(request, { active_provider: 'quick' })
  }
})

test('keeps the choice and the proof during a visit to the settings', async ({ page, request }) => {
  await setImportModule(request, false)
  await openVideo(page, 'Compost maken')
  const video = page.url()
  const proof = page.getByLabel('Waar blijkt de toestemming uit?')
  await page.getByLabel('Ik heb toestemming').check()
  await proof.fill('Mail van 3 mei')

  await page.getByRole('link', { name: 'Over de importmodule' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Importeren' })).toBeVisible()
  // The way back also survives a look at another part of the settings.
  await page.getByRole('link', { name: 'Trends' }).click()
  await page.getByRole('link', { name: 'Terug naar de video' }).click()
  await expect(proof).toHaveValue('Mail van 3 mei')
  expect(page.url()).toBe(video)

  await page.getByRole('link', { name: 'Terug naar Ontdekken' }).click()
  await page.getByRole('article').getByRole('link', { name: 'Compost maken' }).first().click()
  await expect(proof).toHaveValue('Mail van 3 mei')
  // Only for this video.
  await page.getByRole('link', { name: 'Terug naar Ontdekken' }).click()
  await page.getByRole('article').getByRole('link', { name: 'Tomaten kweken' }).first().click()
  await expect(page.getByLabel('Ik heb toestemming')).not.toBeChecked()
})

test('without an AI key it offers both ways out, and leaves no empty project', async ({
  page,
  request,
}) => {
  const before = (await projectSources(request)).length
  await setKey(request, 'anthropic', null)
  await saveSettings(request, {
    active_provider: 'anthropic',
    providers: { anthropic: { model: 'model-x' } },
    general: { ai_notice_accepted: ['anthropic'] },
  })
  try {
    await startOwn(page, 'Growing vegetables')
    await expect(page.getByRole('alert')).toContainText('nog geen sleutel')
    expect(await projectSources(request)).toHaveLength(before)

    await page.getByRole('button', { name: 'Naar de AI-instellingen' }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Highlights kiezen' })).toBeVisible()
    await page.getByRole('link', { name: 'Terug naar de video' }).click()
    await expect(page.getByLabel('Het is mijn eigen video')).toBeChecked()

    await start(page).click()
    await page.getByRole('button', { name: 'Verder zonder AI' }).click()
    await expect(page.getByRole('alert')).toHaveCount(0)
    await expect(page.getByText('Alles blijft op deze computer.')).toBeVisible()
    await expect(start(page)).toBeFocused()
  } finally {
    await saveSettings(request, {
      active_provider: 'quick',
      general: { ai_notice_accepted: [] },
    })
  }
})
