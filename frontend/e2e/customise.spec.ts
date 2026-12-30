import { expect, test, type Page } from '@playwright/test'
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { saveSettings } from './backend'

const folder = mkdtempSync(join(tmpdir(), 'trendknip-customise-'))

/** Answers the prompt that replaces a system dialog outside the desktop app. */
const answer = (page: Page, path: string) => page.once('dialog', (dialog) => void dialog.accept(path))

const background = (page: Page) =>
  page.evaluate(() => getComputedStyle(document.body).backgroundColor)
const token = (page: Page, name: string) =>
  page.evaluate((key) => document.documentElement.style.getPropertyValue(key), name)

const hex = (page: Page, label: string) => page.getByRole('textbox', { name: label, exact: true })

async function setColor(page: Page, label: string, value: string) {
  await hex(page, label).fill(value)
  await hex(page, label).press('Tab')
}

test.use({ locale: 'nl-NL', colorScheme: 'dark' })

test('make, export, delete, import, and switch a theme', async ({ page }) => {
  const file = join(folder, 'zee.trendknip-theme')
  await page.goto('/#/settings/appearance')

  // Built-in themes are read only, so editing starts with a copy.
  await expect(page.getByRole('radio', { name: 'Montage' })).toBeChecked()
  await page.getByRole('button', { name: 'Kopie aanpassen: Montage' }).click()
  await page.getByLabel('Naam').fill('Zee')
  await setColor(page, 'Achtergrond', '#0B2B33')
  await expect.poll(() => background(page)).toBe('rgb(11, 43, 51)')

  // A weak colour gets a warning, and one click makes it readable.
  await setColor(page, 'Rustige tekst', '#4F6D74')
  const warning = page.getByRole('status').filter({ hasText: 'Voor leesbare tekst is 4,5:1 nodig' })
  await expect(warning).toBeVisible()
  await warning.getByRole('button', { name: /^Gebruik #/ }).click()
  await expect(warning).toBeHidden()
  await expect(hex(page, 'Rustige tekst')).not.toHaveValue('#4F6D74')

  await page.getByRole('button', { name: 'Thema opslaan' }).click()
  await expect(page.getByRole('radio', { name: 'Zee' })).toBeChecked()

  answer(page, file)
  await page.getByRole('button', { name: 'Exporteren: Zee' }).click()
  await expect(page.getByText('“Zee” is geëxporteerd.')).toBeVisible()
  expect(JSON.parse(readFileSync(file, 'utf-8'))).toMatchObject({
    name: 'Zee',
    colors: { bg: '#0B2B33' },
  })

  await page.getByRole('button', { name: 'Verwijderen: Zee' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Thema verwijderen' }).click()
  await expect(page.getByRole('radio', { name: 'Zee' })).toHaveCount(0)
  await expect(page.getByText('“Zee” is verwijderd.')).toBeFocused()
  await expect(page.getByRole('radio', { name: 'Montage' })).toBeChecked()
  await expect.poll(() => background(page)).toBe('rgb(27, 36, 48)')

  answer(page, file)
  await page.getByRole('button', { name: 'Thema importeren' }).click()
  await expect(page.getByText('“Zee” is toegevoegd.')).toBeVisible()
  await page.locator('label', { hasText: 'Zee' }).click()
  await expect.poll(() => background(page)).toBe('rgb(11, 43, 51)')

  await page.getByRole('switch', { name: 'Meegaan met je computer' }).click()
  await expect(page.getByRole('radio', { name: 'Zee' })).toBeChecked()
  await page.locator('label', { hasText: 'Daglicht' }).click()
  await expect.poll(() => background(page)).toBe('rgb(243, 246, 249)')
  await expect(page.getByRole('radio', { name: 'Zee' })).not.toBeChecked()

  await page.getByRole('button', { name: 'Standaardthema’s terugzetten' }).click()
  await expect(page.getByRole('radio', { name: 'Montage' })).toBeChecked()
})

test('the first paint already has the chosen theme', async ({ page }) => {
  await page.goto('/#/settings/appearance')
  await page.getByRole('switch', { name: 'Meegaan met je computer' }).click()
  await page.locator('label', { hasText: 'Hoog contrast' }).click()
  await expect.poll(() => background(page)).toBe('rgb(0, 0, 0)')

  // Without the backend there are no settings, so this can only be the remembered theme.
  await page.route(/:\d+\/api\//, (route) => route.abort())
  await page.reload({ waitUntil: 'commit' })
  await expect.poll(() => token(page, '--tk-accent')).toBe('#FFE600')

  // The app itself does not even load here: only the small script before it runs.
  await page.route('**/src/main.tsx', (route) => route.abort())
  await page.reload()
  expect(
    await page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor),
  ).toBe('rgb(0, 0, 0)')

  await page.unrouteAll()
  await page.reload()
  await page.getByRole('button', { name: 'Standaardthema’s terugzetten' }).click()
  await expect.poll(() => background(page)).toBe('rgb(27, 36, 48)')
})

test('a theme in progress shows everywhere and can be left', async ({ page }) => {
  await page.goto('/#/settings/appearance')
  await page.getByRole('button', { name: 'Kopie aanpassen: Montage' }).click()
  await expect(page.getByRole('heading', { name: 'Nieuw thema' })).toBeFocused()

  const height = () => page.getByRole('button', { name: 'Annuleren' }).evaluate((b) => b.clientHeight)
  const roomy = await height()
  await page.getByText('Compact', { exact: true }).click()
  expect(await height()).toBeLessThan(roomy)

  // With the keyboard only.
  const corners = page.getByRole('slider', { name: 'Ronde hoeken' })
  await corners.focus()
  await page.keyboard.press('End')
  expect(await token(page, '--tk-radius')).toBe('24px')

  // Unreadable text would leave the user unable to undo it.
  const save = page.getByRole('button', { name: 'Thema opslaan' })
  await setColor(page, 'Tekst', '#253142')
  await expect(save).toBeDisabled()
  await page.getByRole('button', { name: /^Gebruik #/ }).click()
  await expect(save).toBeEnabled()

  await page.getByRole('link', { name: 'Transcriptie' }).click()
  expect(await token(page, '--tk-radius')).toBe('24px')
  await page.getByRole('link', { name: 'Verder aanpassen' }).click()
  await expect(page.getByLabel('Naam')).toHaveValue('Montage, kopie')
  await page.getByRole('link', { name: 'Transcriptie' }).click()
  await page.getByRole('button', { name: 'Niet bewaren' }).click()
  await expect.poll(() => token(page, '--tk-radius')).toBe('6px')
})

test('explains what is wrong with a hostile theme', async ({ page }) => {
  const file = join(folder, 'hostile.trendknip-theme')
  writeFileSync(
    file,
    JSON.stringify({
      id: '../../x',
      name: '<img src=x onerror=alert(1)>',
      mode: 'dark',
      colors: { bg: 'url(https://example.com/x)', '<b>link</b>': '#FFFFFF' },
      shape: { radius: 6 },
      type: { scale: 9 },
      density: 'comfortable',
      css: 'body{display:none}',
    }),
  )
  await page.goto('/#/settings/appearance')
  answer(page, file)
  await page.getByRole('button', { name: 'Thema importeren' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('css: dit onderdeel is niet toegestaan.')).toBeVisible()
  await expect(dialog.getByText('Achtergrond: dit is geen geldige kleur.')).toBeVisible()
  await expect(dialog.getByText('Tekstgrootte: dit getal')).toBeVisible()
  await expect(dialog.getByText('colors.<b>link</b>')).toBeVisible()
  await dialog.getByRole('button', { name: 'Sluiten' }).click()
  await expect(page.getByRole('radio', { name: 'Montage' })).toBeVisible()
  await expect(page.getByText('<img')).toHaveCount(0)
})

test('make, share, and delete a caption style', async ({ page }) => {
  const file = join(folder, 'fel.trendknip-style')
  await page.goto('/#/settings/captions')
  await page.getByRole('button', { name: 'Kopie aanpassen: Groot en fel' }).click()
  const levels = await page
    .getByRole('main')
    .getByRole('heading')
    .evaluateAll((headings) => headings.map(({ tagName }) => Number(tagName[1])))
  expect(levels.slice(0, 2)).toEqual([1, 2])
  await page.getByLabel('Naam').fill('Fel')
  await page.getByLabel('Lettertype').selectOption('Archivo')
  await setColor(page, 'Kleur van dat woord', '#00E5FF')
  await page.getByRole('switch', { name: 'Vak achter de tekst' }).check()
  await page.getByText('Karaoke', { exact: true }).click()
  await page.getByRole('button', { name: 'Stijl opslaan' }).click()
  await expect(page.getByRole('radio', { name: 'Fel', exact: true })).toBeChecked()

  answer(page, file)
  await page.getByRole('button', { name: 'Exporteren: Fel' }).click()
  await expect(page.getByText('“Fel” is geëxporteerd.')).toBeVisible()
  expect(JSON.parse(readFileSync(file, 'utf-8'))).toMatchObject({
    font: 'Archivo',
    accent: '#00E5FF',
    animation: 'karaoke',
    box: { color: '#000000', opacity: 0.8 },
  })

  await page.getByRole('button', { name: 'Verwijderen: Fel' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Stijl verwijderen' }).click()
  await expect(page.getByRole('radio', { name: 'Groot en fel' })).toBeChecked()

  answer(page, file)
  await page.getByRole('button', { name: 'Stijl importeren' }).click()
  await expect(page.getByRole('radio', { name: 'Fel', exact: true })).toBeVisible()
})

test('updates yt-dlp for real and goes back', async ({ page, request }) => {
  await page.goto('/#/settings/updates')
  const part = page.getByRole('region', { name: /yt-dlp/ })
  await expect(part.getByText('staat uit')).toBeVisible()

  // The module has its own switch elsewhere in the settings.
  await saveSettings(request, {
    imports: { youtube_enabled: true, youtube_consent_at: '2026-12-30T12:00:00Z' },
  })
  await page.reload()

  // The check at the start already found it. PyPI is an imitation, the rest is real.
  const before = await part.getByText('Geïnstalleerde versie').textContent()
  await part.getByRole('button', { name: 'Bijwerken naar 2099.1.1' }).click()
  await expect(part.getByText('Geïnstalleerde versie: 2099.1.1')).toBeVisible({ timeout: 30_000 })
  await expect(part.getByText('Je hebt de nieuwste versie.')).toBeVisible()
  // The buttons to update and to go back disappear after use.
  await expect(part.getByRole('button', { name: 'Nu controleren' })).toBeFocused()
  await part.getByRole('button', { name: 'Vorige versie' }).click()
  await expect(part.getByText(before!.split('Laatst')[0]!)).toBeVisible()
  await expect(part.getByRole('button', { name: 'Vorige versie' })).toHaveCount(0)
  await expect(part.getByRole('button', { name: 'Nu controleren' })).toBeFocused()
  await saveSettings(request, { imports: { youtube_enabled: false } })
})

test('everything stays in reach in a narrow window', async ({ page }) => {
  await page.setViewportSize({ width: 480, height: 800 })
  await page.goto('/#/settings/captions')
  const link = page.getByRole('link', { name: 'Ondertitels' })
  await expect(link).toBeInViewport({ ratio: 0.95 })
  await page.getByRole('button', { name: 'Kopie aanpassen: Karaoke' }).click()
  await expect(page.getByRole('heading', { name: 'Nieuwe stijl' })).toBeFocused()
  await expect(page.getByRole('button', { name: 'Stijl opslaan' })).toBeInViewport({ ratio: 1 })
  await expect(page.getByRole('slider', { name: 'Grootte' })).toBeVisible()
  const overflow = () =>
    page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  expect(await overflow()).toBe(0)

  // Cancelling with the keyboard continues at the gallery, not at the top of the app.
  await page.getByRole('button', { name: 'Annuleren' }).press('Enter')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('radio', { name: 'Groot en fel' })).toBeFocused()
})
