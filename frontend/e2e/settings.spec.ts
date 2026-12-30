import { expect, test, type Page } from '@playwright/test'

const open = (page: Page, section: string) => page.goto(`/#/settings/${section}`)
const saved = (page: Page) => expect(page.getByText('Opgeslagen', { exact: true })).toBeVisible()

const backend = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}`

// One failed test should not leave the next one in another language.
test.beforeEach(async ({ request }) => {
  await request.put(`${backend}/api/settings`, {
    headers: { 'X-TrendKnip-Token': 'dev-token-not-secret' },
    data: { general: { language: 'nl' }, appearance: { follow_system: true } },
  })
})

test('every section opens from the menu and has its own address', async ({ page }) => {
  await page.goto('/#/settings')
  const menu = page.getByRole('navigation', { name: 'Onderdelen van de instellingen' })
  await expect(menu).toBeVisible()
  for (const link of await menu.getByRole('link').all()) {
    const name = (await link.textContent())!
    await link.click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(name)
    await expect(page.getByRole('alert')).toHaveCount(0)
  }
  await expect(page).toHaveURL(/settings\/postiz$/)
})

test('language and theme change at once and are remembered', async ({ page }) => {
  await open(page, 'appearance')
  await page.getByLabel('Taal van de app').selectOption('en')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Appearance')
  await page.getByRole('switch', { name: 'Follow your computer' }).click()
  await page.locator('label', { hasText: 'High contrast' }).click()
  await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(0, 0, 0)')

  await page.reload()
  await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(0, 0, 0)')
  await page.getByRole('switch', { name: 'Follow your computer' }).click()
  await page.getByLabel('Language of the app').selectOption('nl')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Uiterlijk')
})

test('an invalid number is explained and not saved', async ({ page }) => {
  await open(page, 'clips')
  const shortest = page.getByLabel('Kortste clip')
  await shortest.fill('95')
  await shortest.press('Enter')
  await expect(page.getByText('Vul een heel getal in van 5 tot en met 89.')).toBeVisible()
  await page.reload()
  await expect(shortest).toHaveValue('20')

  await shortest.fill('25')
  await shortest.press('Enter')
  await saved(page)
  await page.reload()
  await expect(shortest).toHaveValue('25')
})

test('a key is stored, tested, replaced, and removed without ever being shown', async ({ page }) => {
  await open(page, 'discover')
  const field = page.getByLabel('YouTube-sleutel', { exact: true }).and(page.locator('input'))
  await expect(field).toHaveAttribute('type', 'password')
  await field.fill('wrong-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(page.getByText('Ingesteld en veilig bewaard')).toBeVisible()
  await expect(page.locator('body')).not.toContainText('wrong-key')
  await page.getByRole('button', { name: 'Sleutel testen' }).click()
  await expect(page.getByText('Google herkent deze sleutel niet.')).toBeVisible()

  await page.getByRole('button', { name: 'Vervangen' }).click()
  await field.fill('good-key')
  await page.keyboard.press('Enter')
  await page.getByRole('button', { name: 'Sleutel testen' }).click()
  await expect(page.getByText('De sleutel werkt.')).toBeVisible()

  await page.getByRole('button', { name: 'Verwijderen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Sleutel verwijderen' }).click()
  await expect(field).toBeVisible()
})

test('a keyring that refuses is explained and the key is not lost', async ({ page }) => {
  await page.route('**/api/settings/secrets/postiz_api_key', (route) =>
    route.fulfill({
      status: 503,
      headers: { 'Access-Control-Allow-Origin': '*' },
      json: { detail: { code: 'keyring_unavailable', message: 'refused' } },
    }),
  )
  await open(page, 'postiz')
  const field = page.getByLabel('Sleutel van Postiz')
  await field.fill('some-key')
  await field.press('Enter')
  await expect(page.getByText('Je sleutel is niet opgeslagen')).toBeVisible()
  await expect(field).toHaveValue('some-key')
})

test('a cloud AI is only used after the notice', async ({ page }) => {
  await open(page, 'ai')
  await expect(page.getByRole('radio', { name: 'Zonder AI' })).toBeChecked()
  const claude = page.getByRole('radio', { name: 'Claude van Anthropic' })
  await claude.click()
  const notice = page.getByRole('dialog', { name: 'De tekst van je video gaat naar buiten' })
  await notice.getByRole('button', { name: 'Annuleren' }).click()
  await expect(claude).not.toBeChecked()

  await claude.click()
  await notice.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }).click()
  await expect(claude).toBeChecked()
  await page.getByLabel('Sleutel van de dienst').fill('good-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(page.getByText('Verbonden', { exact: true })).toBeVisible()
  await page.getByLabel('Model', { exact: true }).selectOption('anthropic-snel')
  await page.reload()
  await expect(page.getByLabel('Model', { exact: true })).toHaveValue('anthropic-snel')

  // The notice was read, so it does not come back.
  await page.getByRole('radio', { name: 'Zonder AI' }).check()
  await claude.check()
  await expect(notice).toHaveCount(0)
  await page.getByRole('radio', { name: 'Zonder AI' }).check()
})

test('an Ollama model can be downloaded', async ({ page }) => {
  await open(page, 'ai')
  await page.getByRole('radio', { name: 'AI op je eigen computer (Ollama)' }).check()
  await page.getByLabel('Nog een model downloaden').fill('bestaat-niet')
  await page.getByRole('button', { name: 'Downloaden', exact: true }).click()
  await expect(page.getByRole('progressbar')).toBeVisible()
  await expect(page.getByText('bestaat-niet is niet gedownload.')).toBeVisible()

  await page.getByLabel('Nog een model downloaden').fill('voorbeeld-groot')
  await page.getByRole('button', { name: 'Downloaden', exact: true }).click()
  await expect(page.getByLabel('Model', { exact: true })).toHaveValue('voorbeeld-groot')
  await page.getByRole('radio', { name: 'Zonder AI' }).check()
})

test('a speech model shows its size, downloads, and can be deleted', async ({ page }) => {
  await open(page, 'transcription')
  await expect(page.getByText('484 MB om te downloaden')).toBeVisible()
  await page.getByRole('button', { name: 'Normaal downloaden' }).click()
  await expect(page.getByRole('progressbar')).toBeVisible()
  await expect(page.getByText('Staat op je computer (484 MB).')).toBeVisible()
  await page.getByRole('button', { name: 'Normaal verwijderen' }).click()
  await page.getByRole('button', { name: 'Model verwijderen' }).click()
  await expect(page.getByText('Het gekozen model staat nog niet op je computer.')).toBeVisible()
})

test('the file name shows an example and refuses unsafe characters', async ({ page }) => {
  await open(page, 'export')
  const pattern = page.getByLabel('Opbouw van de naam')
  await expect(page.getByText('Voorbeeld: het-geheim-van-goed-brood_9x16.mp4')).toBeVisible()
  await page.getByRole('button', { name: 'Nummer' }).click()
  await expect(page.getByText('Voorbeeld: het-geheim-van-goed-brood_9x16_1.mp4')).toBeVisible()
  await saved(page)

  await pattern.fill('{title}/{rank}')
  await pattern.press('Enter')
  await expect(page.getByText('Deze tekens kunnen niet in een bestandsnaam')).toBeVisible()
  await page.reload()
  await expect(pattern).toHaveValue('{title}_{ratio}_{rank}')
})

test('YouTube import stays off until the user has read the warning', async ({ page }) => {
  await open(page, 'imports')
  const toggle = page.getByRole('switch', { name: 'Video’s ophalen met yt-dlp' })
  await expect(toggle).not.toBeChecked()
  await toggle.click()
  await page.getByRole('button', { name: 'Uit laten' }).click()
  await expect(toggle).not.toBeChecked()

  await toggle.click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Deze functie heeft die toestemming niet')
  await expect(dialog).toContainText('YouTube kan je sleutel blokkeren')
  await dialog.getByRole('button', { name: 'Ik begrijp het, zet aan' }).click()
  await expect(toggle).toBeChecked()
  await toggle.click()
  await expect(toggle).not.toBeChecked()
})

test('an own Postiz server needs a safe address', async ({ page }) => {
  await open(page, 'postiz')
  await page.getByRole('radio', { name: 'Eigen server' }).check()
  await expect(page.getByText('hooguit 5 mensen per 24 uur')).toBeVisible()
  const address = page.getByLabel('Adres')
  await address.fill('http://postiz.example.com/api')
  await address.press('Enter')
  await expect(page.getByText('Gebruik een adres dat begint met https://.')).toBeVisible()
  await address.fill('https://postiz.example.com/api')
  await address.press('Enter')
  await saved(page)

  await page.getByLabel('Sleutel van Postiz').fill('good-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await page.getByRole('button', { name: 'Verbinding testen' }).click()
  await expect(page.getByText('De verbinding werkt.')).toBeVisible()
  await page.getByRole('radio', { name: 'Postiz Cloud' }).check()
})

test('an error report is saved where the user wants it', async ({ page }, info) => {
  await open(page, 'about')
  page.once('dialog', (dialog) => void dialog.accept(info.outputPath('report.txt')))
  await page.getByRole('button', { name: 'Foutrapport maken' }).click()
  await expect(page.getByText('Het rapport is opgeslagen.')).toBeVisible()
  await page.getByRole('button', { name: 'Licenties bekijken' }).click()
  await expect(page.getByRole('dialog')).toContainText('SIL Open Font License')
})
