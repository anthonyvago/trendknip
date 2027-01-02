import { expect, test, type Page } from '@playwright/test'

import { openProject, stayOnClip, unfold } from './helpers'

const settings = (page: Page) => page.getByRole('region', { name: 'Pauzes' })
const summary = (page: Page) => settings(page).getByRole('status')
const saved = (page: Page) =>
  expect(page.getByRole('status').filter({ hasText: /^Opgeslagen$/ })).toBeVisible()
const word = (page: Page, text: string) =>
  page
    .getByRole('region', { name: 'Transcript' })
    .getByRole('button', { name: text, exact: true })
    .first()
test.beforeEach(async ({ page }) => {
  await stayOnClip(page)
  await openProject(page, 'Podcast aflevering 12')
  await page.getByRole('list', { name: 'Clips, de beste eerst' }).getByRole('button').nth(2).click()
  await unfold(page, 'Pauzes')
})

test('removes pauses, keeps one, and undoes it', async ({ page }) => {
  // Long pauses are what new clips lose.
  await expect(summary(page)).toHaveText(
    'In deze clip zitten geen pauzes van een seconde of langer.',
  )
  await expect(page.locator('[data-pause]')).toHaveCount(0)

  await settings(page).getByText('Laten staan').click()
  await expect(summary(page)).toHaveText('Zonder pauzes wordt de clip 0,5 seconden korter.')

  await settings(page).getByText('Alle weg').click()
  await expect(summary(page)).toHaveText('2 pauzes weg, 0,5 seconden korter.')
  await expect(page.locator('[data-pause]')).toHaveCount(2)

  await settings(page).getByRole('checkbox').first().uncheck()
  await expect(summary(page)).toHaveText('1 pauze weg, 0,3 seconden korter.')
  await expect(page.locator('[data-pause]')).toHaveCount(1)
  await saved(page)

  await page.keyboard.press('Control+z')
  await expect(summary(page)).toHaveText('2 pauzes weg, 0,5 seconden korter.')
  await saved(page)
  await page.reload()
  await expect(summary(page)).toHaveText('2 pauzes weg, 0,5 seconden korter.')

  // Trimming leaves out the pauses that are not in the clip any more.
  await word(page, 'Ja.').click()
  await page.getByRole('button', { name: 'Begin hier' }).click()
  await expect(summary(page)).toHaveText('1 pauze weg, 0,3 seconden korter.')
  await page.keyboard.press('Control+z')
})

test('skips the pause while playing, with the right caption', async ({ page }) => {
  await expect.poll(() => page.evaluate(() => document.querySelector('video')?.readyState)).toBe(4)
  await settings(page).getByText('Alle weg').click()

  // Every moment the video shows, from before the pause until after it.
  await page.evaluate(() => {
    const video = document.querySelector('video')!
    const seen: number[] = []
    Object.assign(window, { seen })
    const look = () => {
      if (!video.seeking && !video.paused) seen.push(video.currentTime)
      requestAnimationFrame(look)
    }
    look()
  })
  await settings(page).getByRole('button', { name: /^Beluister de pauze na/ }).first().click()
  const spoken = page
    .getByRole('region', { name: 'Voorbeeld van de clip' })
    .locator('[data-active]')
  // Any word of the sentence after the pause: the first one is short.
  await expect(spoken).toHaveText(/^(JA\.|IK|ZOU|VEEL)$/)
  await page.getByRole('button', { name: 'Pauzeren' }).click()

  const seen = await page.evaluate(() => (window as unknown as { seen: number[] }).seen)
  const steps = seen.slice(1).map((time, index) => time - seen[index]!)
  // Without the jump over the pause it goes on a few hundredths at a time.
  expect(Math.max(...steps)).toBeGreaterThan(0.2)
})

test('exports the clip without its pauses, and says when it changed again', async ({ page }) => {
  test.setTimeout(240_000)
  // A clip that no other test approves.
  await openProject(page, 'Ondernemen zonder investeerder')
  const second = page.getByRole('list', { name: 'Clips, de beste eerst' }).getByRole('button').nth(1)
  await second.click()
  // On a busy computer the clip before it can still be open.
  await expect(second).toHaveAttribute('aria-current', 'true')
  await unfold(page, 'Pauzes')
  await settings(page).getByText('Alle weg').click()
  await page.getByRole('button', { name: 'Goedkeuren' }).click()
  await page.getByRole('button', { name: 'Clip exporteren' }).click()
  await expect(page.getByText(/^Klaar: /)).toBeVisible({ timeout: 120_000 })

  await settings(page).getByText('Laten staan').click()
  await expect(page.getByText(/^De clip is aangepast na de export/)).toBeVisible()
  await settings(page).getByText('Alle weg').click()
  await expect(page.getByText(/^Klaar: /)).toBeVisible()
})

test('removes a filler word from the sound and the captions, or keeps it', async ({ page }) => {
  await settings(page).getByText('Laten staan').click()
  const box = settings(page).getByRole('checkbox', { name: 'Stopwoordjes weghalen (1)' })
  await expect(box).not.toBeChecked()
  await box.check()
  await expect(page.locator('[data-pause]')).toHaveCount(1)

  const preview = page.getByRole('region', { name: 'Voorbeeld van de clip' })
  await settings(page).getByRole('button', { name: 'Beluister de plek van “eh”' }).click()
  await expect(preview.locator('[data-active]')).toHaveText('EERDER')
  await page.getByRole('button', { name: 'Pauzeren' }).click()
  await expect(preview.locator('svg').last()).not.toContainText('EH,')

  await settings(page).getByRole('checkbox', { name: /^“eh”/ }).uncheck()
  await expect(page.locator('[data-pause]')).toHaveCount(0)
  await saved(page)
  await page.reload()
  await expect(settings(page).getByRole('checkbox', { name: /^“eh”/ })).not.toBeChecked()
  await box.uncheck()
  await saved(page)
})
