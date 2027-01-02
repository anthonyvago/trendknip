import { expect, test, type Page } from '@playwright/test'

import { callApi, saveSettings, setKey } from './backend'

const COMFY = `http://127.0.0.1:${8837 + Number(process.env.TK_PORT_OFFSET ?? 0)}`

test.use({ locale: 'nl-NL' })
test.beforeEach(async ({ request }) => {
  await saveSettings(request, {
    general: { language: 'nl', onboarding_done: true },
    generate: { comfyui_url: COMFY },
    active_provider: 'quick',
  })
})
test.afterEach(async ({ request }) => {
  await callApi(request, 'DELETE', '/test/publish')
  await setKey(request, 'postiz_api_key', null)
  for (const { id, status } of await callApi<{ id: string; status: string }[]>(request, 'GET', '/generate')) {
    if (status === 'queued' || status === 'running') await callApi(request, 'POST', `/generate/${id}/cancel`)
  }
  await saveSettings(request, { generate: { comfyui_url: '' }, active_provider: 'quick' })
})

const style = (page: Page, name: string) => page.getByRole('radio', { name, exact: true })
const card = (page: Page, name: string) =>
  page.getByRole('list', { name: 'Kies een stijl' }).getByRole('listitem').filter({ has: style(page, name) })
const describeVideo = (page: Page) => page.getByLabel('Wat is er te zien?')
const start = (page: Page) => page.getByRole('button', { name: 'Video maken', exact: true })
const row = (page: Page, text: string) =>
  page.getByRole('list', { name: 'Gemaakte video’s' }).getByRole('listitem').filter({ hasText: text })

/** Pictures that are really there, not broken ones. */
const loaded = (page: Page, name: string) =>
  card(page, name)
    .getByRole('img')
    .evaluateAll((all) => all.filter((img) => (img as HTMLImageElement).naturalWidth > 0).length)

test('shows four styles with pictures, also before ComfyUI is connected', async ({ page, request }) => {
  await saveSettings(request, { generate: { comfyui_url: '' } })
  await page.goto('/')
  await page.getByRole('link', { name: 'Maken', exact: true }).click()
  await page.getByRole('link', { name: 'Met je grafische kaart' }).click()
  for (const name of ['2D-animatie', 'Blokkenwereld', 'Jaren 90', 'Modern']) {
    await expect.poll(() => loaded(page, name)).toBe(3)
  }
  await expect(page.getByText('Kies hierboven eerst een stijl.')).toBeVisible()
  await style(page, 'Blokkenwereld').check()
  await describeVideo(page).fill('Een vos')
  await expect(start(page)).toBeDisabled()

  // The way to the settings and back.
  await page.getByRole('link', { name: 'ComfyUI verbinden' }).click()
  const address = page.getByLabel('Adres van ComfyUI')
  await address.fill('https://comfy.example.com')
  await address.press('Enter')
  await expect(page.getByText('Vul een adres in je eigen netwerk in')).toBeVisible()
  await address.fill(COMFY.replace('http://', ''))
  await address.press('Enter')
  await expect(address).toHaveValue(COMFY)
  await page.getByRole('button', { name: 'Verbinding testen' }).click()
  await expect(page.getByText(/Het werkt. ComfyUI 0.50.0 gebruikt .*6950 XT/)).toBeVisible()
  await page.getByRole('link', { name: /Terug/ }).click()
  await expect(describeVideo(page)).toHaveValue('Een vos')
  await expect(start(page)).toBeEnabled()
})

test('makes a video in a style, edits it, and exports it', async ({ page, request }) => {
  await callApi(request, 'POST', '/test/publish')
  await setKey(request, 'postiz_api_key', 'test-key-0123456789')
  await page.goto('/#/create/card')
  await style(page, 'Jaren 90').check()
  await describeVideo(page).fill('A fox jumps over a fence')
  await page.getByRole('button', { name: '2 seconden' }).click()
  await start(page).click()
  const video = row(page, 'A fox jumps over a fence').first()
  await expect(video).toContainText('Jaren 90 · 9:16 · 2 seconden · Proef')
  await expect(video).toContainText('Klaar', { timeout: 20_000 })
  await video.getByRole('link', { name: /bewerken/ }).click()

  await expect(page.getByRole('heading', { level: 1, name: 'A fox jumps over a fence' })).toBeVisible()
  await expect(page.getByRole('listitem').getByText('Gemaakt met AI')).toBeVisible()
  // Nothing is said, so nothing about words.
  await expect(page.getByRole('region', { name: 'Je eigen stem' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'De eerste 3 seconden' })).toHaveCount(0)
  await expect(page.getByRole('slider', { name: 'Begin van de clip' })).toHaveCount(0)
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect.poll(() => page.locator('video').first().evaluate((v: HTMLVideoElement) => v.duration)).toBeGreaterThan(1.9)

  await page.getByRole('button', { name: 'Goedkeuren', exact: true }).click()
  await page.getByRole('button', { name: 'Clip exporteren', exact: true }).click()
  await expect(page.getByText(/Geëxporteerd/).first()).toBeVisible({ timeout: 30_000 })

  // Posting reminds of the rule about AI.
  await page.getByRole('main').getByRole('link', { name: 'Publiceren', exact: true }).click()
  await page.getByRole('checkbox', { name: /Mijn kanaal/ }).check()
  await expect(page.getByText('Deze video is met AI gemaakt')).toBeVisible()

  await page.goto('/#/projects')
  const project = page.getByRole('listitem').filter({ hasText: 'A fox jumps over a fence' }).first()
  await expect(project).toContainText('Gemaakt met AI')
  await expect(project.getByRole('button', { name: /opnieuw/ })).toHaveCount(0)
})

test('makes a style of an idea with AI, and uses it', async ({ page, request }) => {
  await saveSettings(request, { active_provider: 'ollama', providers: { ollama: { model: 'llama3.2' } } })
  await page.goto('/#/create/card')
  await page.getByRole('button', { name: 'Stijl maken met AI' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Hoe moet het eruitzien?').fill('iets met verf')
  await expect(dialog.getByRole('switch', { name: 'Laat Ollama mijn idee uitwerken' })).toBeChecked()
  await dialog.getByRole('button', { name: 'Stijl maken' }).click()
  await expect(dialog).toHaveCount(0)

  await expect(style(page, 'Waterverf')).toBeChecked({ timeout: 15_000 })
  await expect.poll(() => loaded(page, 'Waterverf'), { timeout: 15_000 }).toBe(3)
  await expect(page.getByText('Stijl: Waterverf')).toBeVisible()

  await card(page, 'Waterverf').getByRole('button', { name: /^Aanpassen/ }).click()
  await expect(dialog.getByLabel('Wat het model te lezen krijgt')).toHaveValue(/loose watercolour/)
  await dialog.getByLabel('Naam').fill('Aquarel')
  await dialog.getByRole('button', { name: 'Opslaan' }).click()
  await expect(style(page, 'Aquarel')).toBeChecked()

  await card(page, 'Aquarel').getByRole('button', { name: /^Verwijderen/ }).click()
  await dialog.getByRole('button', { name: 'Verwijderen' }).click()
  await expect(style(page, 'Aquarel')).toHaveCount(0)
  await expect(page.getByText('Kies hierboven eerst een stijl.')).toBeVisible()
})

test('makes examples of a fixed style with the own model, and puts the first ones back', async ({ page }) => {
  await page.goto('/#/create/card')
  const blocks = card(page, 'Blokkenwereld')
  const first = blocks.getByRole('img').first()
  const drawing = await first.getAttribute('src')
  await blocks.getByRole('button', { name: /^Voorbeelden met mijn model/ }).click()
  await expect(first).toHaveAttribute('src', /\/media\/style\/blocks/, { timeout: 15_000 })
  await expect.poll(() => loaded(page, 'Blokkenwereld')).toBe(3)
  await blocks.getByRole('button', { name: /^Eerste voorbeelden terugzetten/ }).click()
  await expect(first).toHaveAttribute('src', drawing!)
})

test('explains what went wrong, and stops when asked', async ({ page }) => {
  await page.goto('/#/create/card')
  await style(page, 'Modern').check()
  await describeVideo(page).fill('te weinig geheugen')
  await start(page).click()
  const failed = row(page, 'te weinig geheugen').first()
  await expect(failed).toContainText('De grafische kaart heeft te weinig geheugen', { timeout: 15_000 })
  await failed.getByRole('button', { name: /^Weghalen/ }).click()
  await expect(row(page, 'te weinig geheugen')).toHaveCount(0)

  await describeVideo(page).fill('heel traag')
  await start(page).click()
  const slow = row(page, 'heel traag').first()
  await expect(slow).toContainText('De grafische kaart is bezig, al')
  await expect(page.getByText('Je kunt de app gewoon sluiten')).toBeVisible()
  await slow.getByRole('button', { name: /^Stoppen met maken/ }).click()
  await expect(slow).toContainText('Geannuleerd')
  await describeVideo(page).fill('')
  await slow.getByRole('button', { name: /^Beschrijving opnieuw/ }).click()
  await expect(describeVideo(page)).toHaveValue('heel traag')
  await expect(describeVideo(page)).toBeFocused()
})
