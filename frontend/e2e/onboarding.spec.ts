import { expect, test, type APIRequestContext } from '@playwright/test'

import { deleteModel, deleteOwnChannels, saveSettings, setYoutubeKey } from './backend'

// The app follows the language of the system until the user chooses one.
test.use({ locale: 'nl-NL' })

const setGeneral = async (request: APIRequestContext, terms: string | null, done: boolean) => {
  const general = { language: done ? 'nl' : null, terms_accepted_at: terms, onboarding_done: done }
  const response = await saveSettings(request, { general })
  expect(response.ok()).toBe(true)
}

test.beforeAll(({ request }) => setYoutubeKey(request, null))
test.beforeEach(({ request }) => setGeneral(request, null, false))
// Leave things as the other tests expect them: past the first start, with a YouTube key.
test.afterAll(async ({ request }) => {
  await setGeneral(request, '2026-12-30T12:00:00Z', true)
  await setYoutubeKey(request)
  await deleteModel(request, 'small')
  await deleteOwnChannels(request)
  await saveSettings(request, { clips: { channel_topic: '' } })
})

test('goes from language to the app, and only consent is required', async ({ page }) => {
  await page.goto('/#/settings/export')
  await expect(page.getByRole('heading', { name: 'Welkom bij TrendKnip' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Instellingen' })).toHaveCount(0)

  // A later step cannot be opened before the terms are accepted.
  await page.goto('/#/welcome/ai')
  await expect(page.getByRole('heading', { name: 'Zo gaat de app met je gegevens om' })).toBeVisible()
  await expect(page.getByText('de Amerikaanse staat Illinois')).toBeVisible()
  await page.getByText('Volledig privacybeleid lezen').click()
  await expect(page.getByRole('heading', { name: 'Welke dienst wat krijgt' })).toBeVisible()
  const agree = page.getByRole('button', { name: 'Akkoord en verder' })
  await expect(agree).toBeDisabled()
  await page.getByRole('checkbox').check()

  // Going back keeps the choice.
  await page.getByRole('button', { name: 'Terug' }).click()
  await page.getByRole('radio', { name: 'English' }).check()
  await expect(page.getByRole('heading', { name: 'Welcome to TrendKnip' })).toBeVisible()
  await page.getByRole('radio', { name: 'Nederlands' }).check()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await expect(page.getByRole('checkbox')).toBeChecked()
  await agree.click()

  await expect(page.getByRole('heading', { name: 'Je eigen video’s en ideeën van YouTube' })).toBeVisible()
  await page.getByRole('button', { name: 'Nu overslaan' }).click()
  // The channel is optional, and its topic is saved for later.
  await expect(page.getByRole('heading', { name: 'Vertel iets over je kanaal' })).toBeVisible()
  await expect(page.getByText('Zonder YouTube-sleutel kies je straks een bestand')).toBeVisible()
  await page.getByLabel('Waar gaat je kanaal over?').fill('Tuinieren voor beginners')
  await page.keyboard.press('Enter')
  await page.getByRole('button', { name: 'Volgende' }).click()
  await expect(page.getByRole('radio', { name: 'Zonder AI' })).toBeChecked()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await page.getByRole('button', { name: 'Nu overslaan' }).click()
  await expect(page.getByText('Overgeslagen')).toBeVisible()
  await expect(page.getByText('Wordt gedownload bij je eerste analyse')).toBeVisible()
  await page.getByRole('button', { name: 'Naar de app' }).click()
  await expect(page.getByRole('navigation', { name: 'Hoofdmenu' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('navigation', { name: 'Hoofdmenu' })).toBeVisible()
})

test('saves a pasted key when moving on, and downloads the model in the background', async ({
  page,
}) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Volgende' }).click()
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Akkoord en verder' }).click()
  await page.locator('input[type=password]').fill('AIza-good-key')
  await page.getByRole('button', { name: 'Nu overslaan' }).click()
  await page.getByLabel('Je eigen kanaal').fill('@bestaatniet')
  await page.getByRole('button', { name: 'Mijn video’s tonen' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await page.getByLabel('Je eigen kanaal').fill('@groendichtbij')
  await page.getByRole('button', { name: 'Mijn video’s tonen' }).click()
  await expect(page.getByText('Toegevoegd: Groen Dichtbij.')).toBeVisible()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await page.getByRole('button', { name: 'Normaal downloaden' }).click()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await expect(page.getByText('Ingesteld', { exact: true })).toBeVisible()
  await expect(page.getByText('Staat op je computer')).toBeVisible()

  // Back to the start and the consent is still there.
  for (let step = 0; step < 5; step++) await page.getByRole('button', { name: 'Terug' }).click()
  await expect(page.getByText('Je bent akkoord gegaan op')).toBeVisible()
})

test('ends with the first video, and opens on the projects without a key', async ({ page, request }) => {
  await setYoutubeKey(request, null)
  await setGeneral(request, '2026-12-30T12:00:00Z', false)
  await page.goto('/#/welcome/done')
  const asked = page.waitForEvent('dialog')
  await page.getByRole('button', { name: 'Voeg je eerste video toe' }).click({ noWaitAfter: true })
  await (await asked).dismiss()
  await expect(page).toHaveURL(/projects$/)
  await page.goto('/')
  await expect(page).toHaveURL(/projects$/)
  await expect(page.getByRole('button', { name: 'Video toevoegen' }).first()).toBeVisible()
})

test('asks for the first video on a slow computer too', async ({ page, request }) => {
  await setGeneral(request, '2026-12-30T12:00:00Z', false)
  await page.addInitScript(() => {
    window.prompt = () => {
      document.title = 'asked'
      return null
    }
  })
  // Navigation has a low priority, so on a slow computer the saved setting used to win.
  // Saving answers at once here, to give it the best chance.
  let settings = {}
  await page.route('**/api/settings', async (route) => {
    if (route.request().method() === 'PUT') {
      return route.fulfill({ headers: { 'Access-Control-Allow-Origin': '*' }, json: settings })
    }
    const response = await route.fetch()
    const stored = await response.json()
    settings = { ...stored, general: { ...stored.general, onboarding_done: true } }
    return route.fulfill({ response })
  })
  const chrome = await page.context().newCDPSession(page)
  for (let attempt = 0; attempt < 6; attempt++) {
    await page.goto('about:blank')
    await page.goto('/#/welcome/done')
    const button = page.getByRole('button', { name: 'Voeg je eerste video toe' })
    await expect(button).toBeVisible()
    await chrome.send('Emulation.setCPUThrottlingRate', { rate: 6 })
    await button.click()
    await expect(page.getByRole('heading', { name: 'Projecten' })).toBeVisible()
    await expect(page).toHaveTitle('asked')
    await chrome.send('Emulation.setCPUThrottlingRate', { rate: 1 })
  }
})

test('tests the key by itself, and never calls a refused key set up', async ({ page, request }) => {
  await setYoutubeKey(request, null)
  await setGeneral(request, '2026-12-30T12:00:00Z', false)
  await page.goto('/#/welcome/youtube')
  const field = page.locator('input[type=password]')
  await field.fill('wrong-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(page.getByText('YouTube herkent deze sleutel niet.')).toBeVisible()

  // It does not stand in the way.
  const next = page.getByRole('button', { name: /Volgende|Nu overslaan/ })
  const toSummary = async () => {
    for (let step = 0; step < 4; step++) await next.click()
    await expect(page.getByRole('heading', { name: 'Je kunt beginnen' })).toBeVisible()
  }
  await toSummary()
  await expect(page.getByText('YouTube accepteert je sleutel niet.')).toBeVisible()
  await expect(page.getByText('Ingesteld', { exact: true })).toHaveCount(0)

  // Without internet nothing is known yet.
  await page.route('**/api/discover/test-key', (route) =>
    route.fulfill({
      headers: { 'Access-Control-Allow-Origin': '*' },
      json: { ok: false, code: 'offline' },
    }),
  )
  for (let step = 0; step < 4; step++) await page.getByRole('button', { name: 'Terug' }).click()
  await page.getByRole('button', { name: 'Vervangen' }).click()
  await field.fill('AIza-good-key')
  await page.keyboard.press('Enter')
  await expect(page.getByText('Nog niet getest: YouTube is niet bereikbaar.')).toBeVisible()
  await toSummary()
  await expect(page.getByText('Bewaard, maar nog niet getest.')).toBeVisible()
})
