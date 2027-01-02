import { expect, test, type Page } from '@playwright/test'

import { callApi, saveSettings } from './backend'
import { openProject, soundFile, unfold } from './helpers'

const section = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
const opening = (page: Page) => section(page, 'De eerste 3 seconden')
const list = (page: Page) => page.getByRole('list', { name: 'Clips, de beste eerst' })
const time = (page: Page) => page.evaluate(() => document.querySelector('video')!.currentTime)
const paused = (page: Page) => page.evaluate(() => document.querySelector('video')!.paused)
const undo = (page: Page) => page.getByRole('button', { name: 'Ongedaan maken' }).click()

test.beforeEach(async ({ request }) => {
  await callApi(request, 'DELETE', '/test/projects')
  await callApi(request, 'POST', '/test/projects/story')
})
test.afterEach(async ({ request }) => {
  await callApi(request, 'DELETE', '/test/projects')
  await saveSettings(request, { clips: { min_duration_s: 8 } })
})

test('says what is weak about the start, and starts at a better sentence', async ({ page }) => {
  await openProject(page, 'Het schilderij van opa')
  await expect(list(page).getByRole('button').first()).toContainText('Zwak begin')
  await expect(list(page).getByRole('button').nth(1)).toContainText('Sterk')
  await expect(list(page).getByRole('button').nth(2)).toContainText('Matig')

  await expect(opening(page).getByRole('blockquote')).toContainText('Dus ja, nou, eh,')
  await expect(opening(page).getByRole('status')).toContainText('begint met een aanloop')
  await expect(opening(page).getByText(/^Dan begint de clip met: “Mijn opa kocht/)).toBeVisible()
  await opening(page).getByRole('button', { name: 'Begin bij de volgende sterke zin' }).click()
  await expect(opening(page).getByRole('blockquote')).toContainText('“Mijn opa kocht')
  await expect(opening(page).getByRole('status')).toContainText('begint meteen met spraak')
  await expect(list(page).getByRole('button').first()).toContainText('Sterk')
  await undo(page)
  await expect(opening(page).getByRole('blockquote')).toContainText('Dus ja, nou, eh,')
  await expect(opening(page).getByRole('status')).toContainText('begint met een aanloop')

  await expect(opening(page).getByText('De clip stopt voordat de clou komt.')).toBeVisible()
  await opening(page).getByRole('button', { name: 'Eindig na de clou' }).click()
  await expect(opening(page).getByText('De clip stopt voordat de clou komt.')).toHaveCount(0)
  // The keyboard goes to what is next: listening to it.
  const listen = opening(page).getByRole('button', { name: 'Nieuwe einde beluisteren' })
  await expect(listen).toBeFocused()
  const before = await time(page)
  await page.keyboard.press('Enter')
  await expect.poll(() => time(page)).toBeGreaterThan(before + 3)
  await undo(page)
  await expect(listen).toHaveCount(0)
})

test('says that the clips are loading, when that takes a moment', async ({ page }) => {
  let release = () => {}
  const held = new Promise<void>((resolve) => (release = resolve))
  await page.route('**/api/jobs/*/clips', async (route) => {
    await held
    await route.continue()
  })
  await page.goto('/#/projects')
  await page.getByRole('link', { name: 'Het schilderij van opa' }).click()
  await expect(page.getByText('Je clips worden geladen…')).toBeVisible()
  release()
  await expect(list(page)).toBeVisible()
  await expect(page.getByText('Je clips worden geladen…')).toHaveCount(0)
})

test('never cuts off what a folded section says', async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 640 })
  await openProject(page, 'Het schilderij van opa')
  await expect(opening(page)).toBeVisible()
  const cut = await page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>('section h2 button span')]
      .filter((text) => text.scrollWidth > text.clientWidth + 1 && text.clientWidth > 0)
      .map((text) => text.textContent),
  )
  expect(cut).toEqual([])
})

test('plays only the first and the last seconds', async ({ page }) => {
  await openProject(page, 'Het schilderij van opa')
  await list(page).getByRole('button').nth(1).click()
  await expect(list(page).getByRole('button').nth(1)).toHaveAttribute('aria-current', 'true')
  await expect
    .poll(() => page.evaluate(() => document.querySelector('video')?.readyState), { timeout: 30_000 })
    .toBe(4)
  const start = await time(page)
  await opening(page).getByRole('button', { name: 'Beluister: eerste 3 seconden' }).click()
  await expect.poll(() => paused(page)).toBe(false)
  await expect.poll(() => paused(page), { timeout: 15_000 }).toBe(true)
  expect((await time(page)) - start).toBeCloseTo(3, 0)

  await opening(page).getByRole('button', { name: 'Beluister: laatste 3 seconden' }).click()
  await expect.poll(() => paused(page)).toBe(false)
  const from = await time(page)
  await expect.poll(() => paused(page), { timeout: 15_000 }).toBe(true)
  expect(from - start).toBeGreaterThan(8)
  expect((await time(page)) - from).toBeLessThan(3.5)
})

test('chooses a title, and warns about one that does not work', async ({ page }) => {
  await openProject(page, 'Het schilderij van opa')
  await unfold(page, 'Titel')
  const titles = section(page, 'Titel')
  const field = page.getByRole('textbox', { name: 'Titel van de clip' })
  await expect(titles.getByRole('status')).toHaveText('42 van 60 tekens')

  await titles.getByRole('button', { name: 'Waarom een museum mij terugbelde' }).click()
  await expect(field).toHaveValue('Waarom een museum mij terugbelde')
  await opening(page).getByRole('button', { name: 'Eindig na de clou' }).click()
  await titles.getByRole('button', { name: /^Elf miljoen euro/ }).click()
  await expect(titles.getByRole('status')).toContainText('De titel verklapt het einde')
  await undo(page)
  await expect(field).toHaveValue('Waarom een museum mij terugbelde')

  await field.fill('Mijn opa kocht een')
  await expect(titles.getByRole('status')).toContainText('lijkt afgebroken')
})

test('shows the suggested text at the start', async ({ page }) => {
  await openProject(page, 'Het schilderij van opa')
  const preview = page.getByRole('region', { name: 'Voorbeeld van de clip' })
  await expect(preview.getByText('HING', { exact: true })).toHaveCount(0)
  await opening(page).getByRole('button', { name: 'Toon in het begin' }).click()
  await expect(preview.getByText('HING', { exact: true }).first()).toBeVisible()
  await opening(page).getByRole('button', { name: 'Niet meer tonen' }).click()
  await expect(preview.getByText('HING', { exact: true })).toHaveCount(0)
})

test('makes a clip of a part of your own, with the keyboard', async ({ page }) => {
  await openProject(page, 'Het schilderij van opa')
  await page.getByRole('button', { name: 'Zelf een stuk kiezen' }).click()
  const dialog = page.getByRole('dialog', { name: 'Zelf een stuk kiezen' })
  await expect(dialog.getByText('Nog niets gekozen')).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Clip maken' })).toBeDisabled()

  await expect(dialog.getByRole('button', { name: 'Weken', exact: true })).toBeAttached()
  await dialog.getByRole('textbox', { name: 'Zoeken in de tekst' }).fill('zwarte olifant')
  await page.keyboard.press('Enter')
  await expect(dialog.getByText('Dat wordt in deze video niet gezegd.')).toBeVisible()
  await dialog.getByRole('textbox', { name: 'Zoeken in de tekst' }).fill('weken later')
  await page.keyboard.press('Enter')
  await expect(dialog.getByRole('button', { name: 'Weken', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true',
  )
  await dialog.getByRole('button', { name: 'Begin hier' }).press('Enter')
  await expect(dialog.getByText(/^Lengte: 0:0\d$/)).toBeVisible()
  await dialog.getByRole('button', { name: 'waard!', exact: true }).click()
  await dialog.getByRole('button', { name: 'Eindig hier' }).press('Enter')
  await dialog.getByRole('button', { name: 'Clip maken' }).press('Enter')

  await expect(dialog).toHaveCount(0)
  const own = list(page).getByRole('button').nth(3)
  await expect(own).toHaveAttribute('aria-current', 'true')
  await expect(own).toContainText('Zelf gekozen')
  await expect(own).toContainText('Weken later stopte er een zwarte auto voor mijn huis')
  await expect(opening(page).getByRole('blockquote')).toContainText('Weken later stopte er')
})

test('is honest when nothing was found, and helps with a part of your own', async ({ page }) => {
  await page.goto('/#/projects')
  await page.getByRole('link', { name: 'Een rustig gesprek', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Geen sterk moment gevonden' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Lengte van clips aanpassen' })).toBeVisible()
  await page.getByRole('button', { name: 'Andere methode proberen' }).click()
  await page.getByRole('dialog').press('Escape')
  await page.getByRole('button', { name: 'Zelf een stuk kiezen' }).click()
  const dialog = page.getByRole('dialog', { name: 'Zelf een stuk kiezen' })
  await dialog.getByRole('button', { name: 'Veertig', exact: true }).click()
  await dialog.getByRole('button', { name: 'Begin hier' }).click()
  await dialog.getByRole('button', { name: 'Clip maken' }).click()
  await expect(list(page).getByRole('button')).toHaveCount(1)
  await expect(list(page)).toContainText('Zelf gekozen')
})

test('offers to choose again when the shortest length left moments out', async ({ page, request }) => {
  const open = async () => {
    await page.goto('/#/projects')
    await page.reload()
    await page.getByRole('link', { name: 'Een rustig gesprek', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Geen sterk moment gevonden' })).toBeVisible()
  }
  await open()
  await expect(page.getByRole('button', { name: /^Opnieuw kiezen vanaf/ })).toHaveCount(0)

  await saveSettings(request, { clips: { min_duration_s: 20 } })
  await open()
  await expect(page.getByText('Je hebt ingesteld dat een clip minstens 20 seconden duurt.')).toBeVisible()
  await page.getByRole('button', { name: 'Opnieuw kiezen vanaf 8 seconden' }).click()
  // The search starts again right away, with the new length.
  await expect(list(page).getByRole('button').first()).toBeVisible({ timeout: 30_000 })
  const settings = await callApi<{ clips: { min_duration_s: number } }>(request, 'GET', '/settings')
  expect(settings.clips.min_duration_s).toBe(8)
})

test('hears an introduction first, and goes from the reminder to the voice', async ({ page }) => {
  await openProject(page, 'Het schilderij van opa')
  const reminder = page.getByText(/^Video van een ander\./)
  await expect(reminder).toContainText('je eigen stem en eigen beeld')
  await expect(page.getByRole('region', { name: 'Je eigen stem' }).getByText('Opnemen')).toHaveCount(0)
  await reminder.getByRole('button', { name: 'Je stem toevoegen' }).press('Enter')
  const voice = section(page, 'Je eigen stem')
  await expect(voice.getByRole('heading').getByRole('button')).toBeFocused()
  await expect(voice.getByRole('button', { name: 'Opnemen' })).toBeInViewport()

  page.once('dialog', (dialog) => void dialog.accept(soundFile('inleiding.wav', 2)))
  await voice.getByRole('button', { name: 'Geluidsbestand kiezen' }).click()
  await expect(voice.getByRole('listitem')).toHaveCount(1)
  // Only what is still missing is left.
  await expect(reminder).toContainText('eigen beeld of je mening')
  await expect(reminder).not.toContainText('je eigen stem')
  await expect(reminder.getByRole('button')).toHaveCount(0)

  // The words of the introduction, and no judgement of a start that is no longer the start.
  await expect(opening(page).getByRole('blockquote')).toContainText('“Iedereen vraagt Dus ja')
  const judgement = opening(page).getByRole('status')
  await expect(judgement).toContainText('Een kijker hoort eerst je eigen inleiding van 2 seconden')
  await expect(judgement).not.toContainText('begint met een aanloop')
  await expect(opening(page).getByText(/^Na je inleiding begint de video dan met/)).toBeVisible()
  await expect(list(page).getByRole('button').first()).toContainText('Sterk')

  // Two seconds of introduction and one of the video.
  await expect
    .poll(() => page.evaluate(() => document.querySelector('video')?.readyState), { timeout: 30_000 })
    .toBe(4)
  const start = await time(page)
  await opening(page).getByRole('button', { name: 'Beluister: eerste 3 seconden' }).click()
  await expect(page.getByRole('button', { name: 'Pauzeren' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Afspelen', exact: true })).toBeVisible({
    timeout: 15_000,
  })
  expect((await time(page)) - start).toBeCloseTo(1, 0)
  await expect(page.getByText('0:03 / 0:24')).toBeVisible()
})
