import { expect, test, type APIRequestContext } from '@playwright/test'

const backend = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}`
const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }

// The app follows the language of the system until the user chooses one.
test.use({ locale: 'nl-NL' })

const setGeneral = async (request: APIRequestContext, terms: string | null, done: boolean) => {
  const general = { language: done ? 'nl' : null, terms_accepted_at: terms, onboarding_done: done }
  const response = await request.put(`${backend}/api/settings`, { headers, data: { general } })
  expect(response.ok()).toBe(true)
}

test.beforeEach(({ request }) => setGeneral(request, null, false))
// Leave things as the other tests expect them: past the first start, nothing set up.
test.afterAll(async ({ request }) => {
  await setGeneral(request, '2026-12-30T12:00:00Z', true)
  await request.delete(`${backend}/api/settings/secrets/youtube_api_key`, { headers })
  await request.delete(`${backend}/api/models/small`, { headers })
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

  await expect(page.getByRole('heading', { name: 'Zie wat er populair is op YouTube' })).toBeVisible()
  await page.getByRole('button', { name: 'Nu overslaan' }).click()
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
  await page.locator('input[type=password]').fill('good-key')
  await page.getByRole('button', { name: 'Nu overslaan' }).click()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await page.getByRole('button', { name: 'Normaal downloaden' }).click()
  await page.getByRole('button', { name: 'Volgende' }).click()
  await expect(page.getByText('Ingesteld', { exact: true })).toBeVisible()
  await expect(page.getByText('Staat op je computer')).toBeVisible()

  // Back to the start and the consent is still there.
  for (let step = 0; step < 4; step++) await page.getByRole('button', { name: 'Terug' }).click()
  await expect(page.getByText('Je bent akkoord gegaan op')).toBeVisible()
})
