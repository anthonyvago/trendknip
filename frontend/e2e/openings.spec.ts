import { expect, test, type Page } from '@playwright/test'

import { callApi } from './backend'
import { openProject, unfold } from './helpers'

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
test.afterEach(({ request }) => callApi(request, 'DELETE', '/test/projects'))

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
  await page.getByRole('link', { name: 'Een rustig gesprek' }).click()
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
