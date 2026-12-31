import { createServer } from 'node:http'
import type { AddressInfo } from 'node:net'

import { expect, test, type Page } from '@playwright/test'

import { addTopic, callApi, deleteSource, saveSettings, setKey, setYoutubeKey } from './backend'
import { fakeThumbnails } from './thumbnails'

const open = (page: Page, section: string) => page.goto(`/#/settings/${section}`)
const saved = (page: Page) => expect(page.getByText('Opgeslagen', { exact: true })).toBeVisible()

const backend = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}`

const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }

// A test should not depend on what the one before it left behind.
test.beforeEach(async ({ request }) => {
  await saveSettings(request, {
    general: { language: 'nl', ai_notice_accepted: [] },
    active_provider: 'quick',
    providers: {
      anthropic: { model: '' },
      ollama: { model: '' },
      openai: { model: '', base_url: null },
    },
    appearance: { follow_system: true },
    discover: { region: 'NL', interval_hours: 3 },
  })
  await request.delete(`${backend}/api/settings/secrets/anthropic`, { headers })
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
  await expect(shortest).toHaveValue('8')

  await shortest.fill('25')
  await shortest.press('Enter')
  await saved(page)
  await page.reload()
  await expect(shortest).toHaveValue('25')
})

test('a key is stored, tested, replaced, and removed without ever being shown', async ({
  page,
  request,
}) => {
  await setYoutubeKey(request, null)
  await open(page, 'discover')
  const field = page.getByLabel('YouTube-sleutel', { exact: true }).and(page.locator('input'))
  await expect(field).toHaveAttribute('type', 'password')
  await field.fill('wrong-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(page.getByText('Ingesteld en veilig bewaard')).toBeVisible()
  await expect(page.locator('body')).not.toContainText('wrong-key')
  await expect(page.getByRole('button', { name: 'Vervangen' })).toBeFocused()
  // Saving tests the key by itself.
  await expect(page.getByText('YouTube herkent deze sleutel niet.')).toBeVisible()

  await page.getByRole('button', { name: 'Vervangen' }).click()
  await field.fill('AIza-good-key')
  await page.keyboard.press('Enter')
  await expect(page.getByText('De sleutel werkt.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Vervangen' })).toBeFocused()
  await page.getByRole('button', { name: 'Sleutel testen' }).click()
  await expect(page.getByText('De sleutel werkt.')).toBeVisible()

  await page.getByRole('button', { name: 'Verwijderen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Sleutel verwijderen' }).click()
  await expect(field).toBeVisible()
  await expect(page.getByRole('main')).toBeFocused()
  await setYoutubeKey(request)
})

test('an interval without room for all topics is refused and explained', async ({
  page,
  request,
}) => {
  const added: string[] = []
  for (let n = 1; n <= 5; n++) {
    const response = await addTopic(request, `interval ${n}`)
    added.push((await response.json()).id)
  }
  await open(page, 'discover')
  const interval = page.getByLabel('Lijst bijwerken')
  await interval.selectOption('2')
  await expect(page.getByText('er is dan plek voor 6 onderwerpen')).toBeVisible()
  await expect(interval).toHaveValue('3')
  await interval.selectOption('4')
  await saved(page)
  await expect(page.getByText('er is dan plek voor')).toHaveCount(0)
  await expect(interval).toHaveValue('4')
  for (const id of added) await deleteSource(request, id)
})

test('another country fetches the list again', async ({ page }) => {
  await fakeThumbnails(page)
  await open(page, 'discover')
  const country = page.getByLabel('Land', { exact: true })
  // Suriname comes from YouTube, not from the list the app falls back on.
  await country.selectOption({ label: 'Suriname' })
  await saved(page)
  await page.getByRole('link', { name: 'Ontdekken' }).click()
  await expect(page.getByRole('article').first()).toContainText('(deel 30)', { timeout: 10_000 })
})

test('staying active in the background is off until chosen', async ({ page }) => {
  await open(page, 'discover')
  const toggle = page.getByRole('switch', { name: 'Actief blijven in de achtergrond' })
  await expect(toggle).not.toBeChecked()
  await toggle.click()
  await saved(page)
  await page.reload()
  await expect(toggle).toBeChecked()
  await toggle.click()
  await expect(toggle).not.toBeChecked()
})

test('YouTube data goes after a clear warning, own topics stay', async ({ page }) => {
  await fakeThumbnails(page)
  await open(page, 'discover')
  const erase = page.getByRole('button', { name: 'Alle YouTube-gegevens wissen' })
  await erase.click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(erase).toBeFocused()
  await erase.click()
  await expect(dialog).toContainText('Welke video’s je hebt bewaard, verborgen of gezien')
  await expect(dialog).toContainText('Je projecten, clips en bestanden')
  await dialog.getByRole('button', { name: 'Gegevens wissen' }).click()
  await expect(page.getByText('De gegevens zijn gewist.')).toBeVisible()

  await page.getByRole('link', { name: 'Ontdekken' }).click()
  await expect(page.getByRole('heading', { name: 'Nog geen video’s' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Moestuin', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Nu bijwerken' }).first().click()
  await expect(page.getByRole('article').first()).toBeVisible()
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
  await expect(page.getByText('Er is niets gewijzigd, omdat de sleutelhanger')).toBeVisible()
  await expect(field).toHaveValue('some-key')
})

test('a key that could not be removed is reported and stays', async ({ page, request }) => {
  await setKey(request, 'postiz_api_key', 'some-key')
  await page.route('**/api/settings/secrets/postiz_api_key', (route) =>
    route.fulfill({
      status: 503,
      headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': '*' },
      json: { detail: { code: 'keyring_unavailable', message: 'refused' } },
    }),
  )
  await open(page, 'postiz')
  await page.getByRole('button', { name: 'Verwijderen' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Sleutel verwijderen' }).click()
  await expect(dialog.getByRole('alert')).toContainText('sleutelhanger')
  await dialog.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByText('Ingesteld en veilig bewaard')).toBeVisible()
  await setKey(request, 'postiz_api_key', null)
})

/** A server that writes down which keys it gets. */
async function listen(): Promise<{ url: string; keys: string[]; stop: () => void }> {
  const keys: string[] = []
  const server = createServer((request, response) => {
    keys.push(request.headers.authorization ?? '')
    response.setHeader('Content-Type', 'application/json')
    response.end(JSON.stringify({ connected: true, object: 'list', data: [{ id: 'thuis' }] }))
  })
  await new Promise<void>((done) => server.listen(0, '127.0.0.1', done))
  const { port } = server.address() as AddressInfo
  return { url: `http://127.0.0.1:${port}`, keys, stop: () => server.close() }
}

test('a stored AI key does not go to another address', async ({ page, request }) => {
  await saveSettings(request, {
    general: { ai_notice_accepted: ['openai'] },
    providers: { openai: { base_url: null } },
  })
  await setKey(request, 'openai', 'sk-of-openai')
  const other = await listen()

  await open(page, 'ai')
  await page.getByRole('radio', { name: 'OpenAI' }).check()
  await expect(page.getByText('Ingesteld en veilig bewaard')).toBeVisible()
  await page.getByText('Een andere dienst gebruiken').click()
  const address = page.getByLabel('Adres')
  await address.fill(`${other.url}/v1`)
  await address.press('Enter')

  // The server at home answers, without ever seeing the key.
  const host = new URL(other.url).host
  await expect(page.getByText(`De app stuurt hem niet naar ${host}.`)).toBeVisible()
  // The first list of models takes long on a busy computer: it loads every AI library.
  await expect(page.getByLabel('Model', { exact: true })).toContainText('thuis', {
    timeout: 20_000,
  })
  expect(other.keys.length).toBeGreaterThan(0)
  expect(other.keys.join()).not.toContain('sk-of-openai')

  const key = page.getByLabel('Sleutel van de dienst').and(page.locator('input'))
  await key.fill('sk-of-home')
  await key.press('Enter')
  await expect(page.getByText('Ingesteld en veilig bewaard')).toBeVisible()
  await expect.poll(() => other.keys.at(-1)).toBe('Bearer sk-of-home')

  // Back to OpenAI: now the key of the other server stays behind.
  await address.fill('')
  await address.press('Enter')
  await expect(page.getByText(`Je opgeslagen sleutel hoort bij ${host}.`)).toBeVisible()
  await page.getByRole('button', { name: 'Opgeslagen sleutel verwijderen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Sleutel verwijderen' }).click()
  await expect(page.getByText('Je opgeslagen sleutel hoort bij')).toHaveCount(0)
  other.stop()
})

test('the key of Postiz Cloud does not go to an own server', async ({ page, request }) => {
  await saveSettings(request, { publish: { postiz_mode: 'cloud', postiz_url: '' } })
  await setKey(request, 'postiz_api_key', 'cloud-key')
  const own = await listen()

  await open(page, 'postiz')
  await page.getByRole('radio', { name: 'Eigen server' }).check()
  await expect(page.getByText('Vul eerst het adres van de server in.')).toBeVisible()
  await page.getByLabel('Adres').fill(own.url)
  await page.getByLabel('Adres').press('Enter')
  await expect(page.getByText('Je opgeslagen sleutel hoort bij')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Verbinding testen' })).toHaveCount(0)
  expect(own.keys).toEqual([])

  await page.getByLabel('Sleutel van Postiz').fill('own-key')
  await page.getByLabel('Sleutel van Postiz').press('Enter')
  await page.getByRole('button', { name: 'Verbinding testen' }).click()
  await expect(page.getByText('De verbinding werkt.')).toBeVisible()
  expect(new Set(own.keys)).toEqual(new Set(['own-key']))

  await setKey(request, 'postiz_api_key', null)
  await saveSettings(request, { publish: { postiz_mode: 'cloud', postiz_url: '' } })
  own.stop()
})

test('a cloud AI is only used after the notice', async ({ page }) => {
  await open(page, 'ai')
  await expect(page.getByText('De volgende analyse kiest highlights zonder AI.')).toBeVisible()
  const claude = page.getByRole('radio', { name: 'Claude van Anthropic' })
  await claude.click()
  const notice = page.getByRole('dialog', { name: 'De tekst van je video gaat naar buiten' })
  await notice.getByRole('button', { name: 'Annuleren' }).click()
  await expect(claude).not.toBeChecked()

  await claude.click()
  await notice.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }).click()
  await expect(claude).toBeChecked()
  await expect(page.getByText('Er ontbreekt nog een sleutel.')).toBeVisible()

  // The notice was read, so it does not come back.
  await page.getByRole('button', { name: 'Verder zonder AI' }).click()
  await expect(page.getByRole('radio', { name: 'Zonder AI' })).toBeChecked()
  await claude.check()
  await expect(notice).toHaveCount(0)
})

test('the user always knows what the next analysis will use', async ({ page }) => {
  await open(page, 'ai')
  await page.getByRole('radio', { name: 'Claude van Anthropic' }).click()
  await page.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }).click()
  await page.getByLabel('Sleutel van de dienst').fill('good-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(page.getByText('Verbonden', { exact: true })).toBeVisible()
  await expect(page.getByText('Zo lukt de volgende analyse niet.')).toBeVisible()
  await page.getByLabel('Model', { exact: true }).selectOption('voorbeeld-snel')
  const ready = page.getByText(
    'De volgende analyse gebruikt Claude van Anthropic met het model Voorbeeld snel.',
  )
  await expect(ready).toBeVisible()
  await page.reload()
  await expect(ready).toBeVisible()

  await page.getByRole('button', { name: 'Vervangen' }).click()
  await page.getByLabel('Sleutel van de dienst').fill('wrong-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(page.getByText('De dienst accepteert je sleutel niet.')).toBeVisible()
  await expect(ready).toHaveCount(0)
  await page.getByRole('button', { name: 'Verder zonder AI' }).click()
})

test('a choice does not jump back when the computer is slow', async ({ page }) => {
  await open(page, 'ai')
  await expect(page.getByRole('radio', { name: 'Zonder AI' })).toBeChecked()
  // Saving takes a while, and answers from before that arrive even later.
  await page.route('**/api/settings', async (route) => {
    const saves = route.request().method() === 'PUT'
    if (saves) await page.waitForTimeout(300)
    const response = await route.fetch()
    if (!saves) await page.waitForTimeout(800)
    await route.fulfill({ response })
  })
  const ollama = page.getByRole('radio', { name: 'Je eigen AI, thuis (Ollama)' })
  await ollama.click()
  await saved(page)
  await page.waitForTimeout(1000)
  await expect(ollama).toBeChecked()
  await page.unrouteAll({ behavior: 'wait' })
  await page.getByRole('radio', { name: 'Zonder AI' }).click()
  await saved(page)
})

test('an address outside the own network asks for the notice after all', async ({
  page,
  request,
}) => {
  const { providers } = await callApi<{ providers: { ollama: { base_url: string } } }>(
    request,
    'GET',
    '/settings',
  )
  await open(page, 'ai')
  await page.getByRole('radio', { name: 'Je eigen AI, thuis (Ollama)' }).check()
  await page.getByRole('radio', { name: 'Op een andere computer in mijn netwerk' }).check()
  const address = page.getByLabel('Adres')
  await address.fill('https://ollama.invalid')
  await address.press('Enter')
  await expect(page.getByText('Lees eerst wat er naar deze AI gaat.')).toBeVisible()
  await page.getByRole('button', { name: 'Lees wat er naar buiten gaat' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Annuleren' }).click()
  await page.getByRole('radio', { name: 'Op deze computer' }).check()
  await expect(page.getByText('Lees eerst wat er naar deze AI gaat.')).toHaveCount(0)
  await page.getByRole('radio', { name: 'Zonder AI' }).check()
  await saved(page)
  await saveSettings(request, { providers: { ollama: providers.ollama } })
})

test('the notice names the server, and another server asks again', async ({ page, request }) => {
  // Reserved names: nothing answers there.
  await saveSettings(request, {
    active_provider: 'openai',
    providers: { openai: { base_url: 'https://een.invalid/v1' } },
  })
  const unread = page.getByText('Lees eerst wat er naar deze AI gaat.')
  const read = page.getByRole('button', { name: 'Lees wat er naar buiten gaat' })
  const dialog = page.getByRole('dialog', { name: 'De tekst van je video gaat naar buiten' })
  const agree = dialog.getByRole('button', { name: 'Begrepen, deze AI gebruiken' })
  const address = page.getByLabel('Adres')
  const go = async (to: string) => {
    await address.fill(to)
    await address.press('Enter')
  }

  await open(page, 'ai')
  await read.click()
  await expect(dialog).toContainText('als tekst, naar een.invalid.')
  await agree.click()
  await expect(unread).toHaveCount(0)

  await page.getByText('Een andere dienst gebruiken').click()
  await go('https://twee.invalid/v1')
  await read.click()
  await expect(dialog).toContainText('als tekst, naar twee.invalid.')
  await dialog.getByRole('button', { name: 'Annuleren' }).click()

  // The text leaves this computer here too.
  await go('http://nas.invalid.local:1234/v1')
  await read.click()
  await expect(dialog).toContainText('als tekst, naar nas.invalid.local:1234.')
  await agree.click()
  await expect(unread).toHaveCount(0)

  await go('https://een.invalid/v2')
  await saved(page)
  await expect(unread).toHaveCount(0)
})

test('an Ollama model can be downloaded, but not one in the cloud', async ({ page }) => {
  await open(page, 'ai')
  await page.getByRole('radio', { name: 'Je eigen AI, thuis (Ollama)' }).check()
  const model = page.getByLabel('Model', { exact: true })
  await expect(model.getByRole('option')).toHaveText(['Kies een model', 'klein:1b'])

  const name = page.getByLabel('Nog een model downloaden')
  const download = page.getByRole('button', { name: 'Downloaden', exact: true })
  await name.fill('groot:120b-cloud')
  await download.click()
  await expect(page.getByText('Dit model draait op de servers van Ollama')).toBeVisible()
  await name.fill('bestaat-niet')
  await download.click()
  await expect(page.getByText('bestaat-niet is niet gedownload.')).toBeVisible()

  await name.fill('voorbeeld:7b')
  await download.click()
  await expect(page.getByRole('progressbar')).toBeVisible()
  await expect(model).toHaveValue('voorbeeld:7b')
  await expect(page.getByText('Ollama met het model voorbeeld:7b.')).toBeVisible()
  await page.getByRole('radio', { name: 'Zonder AI' }).check()
})

test('a speech model downloads, can be stopped, and can be deleted', async ({ page }) => {
  await open(page, 'transcription')
  await expect(page.getByText('De volgende analyse gebruikt het spraakmodel Normaal.')).toBeVisible()
  await expect(page.getByText('De app downloadt het dan eerst (486 kB).')).toBeVisible()

  // Downloading the first model also chooses it.
  await page.getByText('Andere modellen').click()
  await page.getByRole('button', { name: 'Heel groot downloaden' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText('gebruikt het spraakmodel Heel groot.')).toBeVisible()
  await expect(page.getByRole('progressbar')).toBeVisible()
  // Waiting for the answer does not take the keyboard focus away.
  await expect(page.getByRole('button', { name: 'Download van Heel groot stoppen' })).toBeFocused()
  await page.getByRole('button', { name: 'Download van Heel groot stoppen' }).click()
  await expect(page.getByRole('progressbar')).toHaveCount(0)

  await page.getByRole('button', { name: 'Normaal downloaden' }).click()
  await expect(page.getByText('gebruikt het spraakmodel Normaal.')).toBeVisible()
  await expect(page.getByText('Staat op je computer (486 kB).')).toBeVisible()
  await expect(page.getByText('De app downloadt het dan eerst')).toHaveCount(0)
  await page.getByRole('button', { name: 'Normaal verwijderen' }).click()
  await page.getByRole('button', { name: 'Model verwijderen' }).click()
  await expect(page.getByText('De app downloadt het dan eerst')).toBeVisible()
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

test('an own Postiz server needs a safe address', async ({ page, request }) => {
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

  // From here on the stand-in for Postiz answers, on this computer.
  const postiz = await callApi<{ address: string }>(request, 'GET', '/test/publish')
  await address.fill(postiz.address)
  await address.press('Enter')
  await saved(page)
  const test = page.getByRole('button', { name: 'Verbinding testen' })
  await page.getByLabel('Sleutel van Postiz').fill('wrong-key')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await test.click()
  await expect(page.getByText('Postiz accepteert deze sleutel niet.')).toBeVisible()
  await setKey(request, 'postiz_api_key', 'test-key-0123456789')
  await test.click()
  await expect(page.getByText('De verbinding werkt.')).toBeVisible()
  await setKey(request, 'postiz_api_key', null)
  await page.getByRole('radio', { name: 'Postiz Cloud' }).check()
})

test('an error report is saved where the user wants it', async ({ page }, info) => {
  await open(page, 'about')
  page.once('dialog', (dialog) => void dialog.accept(info.outputPath('report.txt')))
  await page.getByRole('button', { name: 'Foutrapport maken' }).click()
  await expect(page.getByText('Het rapport is opgeslagen.')).toBeVisible()
  await page.getByText('Volledig privacybeleid lezen').click()
  await expect(page.getByRole('heading', { name: 'Waar je sleutels staan' })).toBeVisible()
  await page.getByRole('link', { name: 'hieronder' }).click()
  await expect(page.getByRole('heading', { name: 'Gegevens van YouTube' })).toBeInViewport()
  await expect(page).toHaveURL(/settings\/about$/)
  await page.getByRole('button', { name: 'Licenties bekijken' }).click()
  await expect(page.getByRole('dialog')).toContainText('SIL Open Font License')
})

test('the graphics chip of a Mac is a choice, and the settings say what the trial found', async ({
  page,
}) => {
  await page.route('**/api/system', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...(await response.json()), accel: 'mps' } })
  })
  let chip: object | null = null
  await page.route('**/api/models', async (route) => {
    const response = await route.fetch()
    const models = (await response.json()) as object[]
    await route.fulfill({ response, json: models.map((model) => ({ ...model, chip })) })
  })
  const option = page.getByRole('switch', { name: 'Grafische chip gebruiken (experimenteel)' })

  await open(page, 'transcription')
  await expect(option).not.toBeChecked()
  await option.click()
  await expect(page.getByText('De app probeert dit bij je volgende video')).toBeVisible()

  chip = { outcome: 'chip', gain: 2.14 }
  await page.reload()
  await expect(page.getByText('is de chip van deze Mac 2,1 keer zo snel')).toBeVisible()

  chip = { outcome: 'slower', gain: 0.8 }
  await page.reload()
  await expect(page.getByText('blijft de app de processor gebruiken')).toBeVisible()
  await option.click()
  await expect(option).not.toBeChecked()
  await expect(page.getByText('blijft de app de processor gebruiken')).toBeHidden()
})
