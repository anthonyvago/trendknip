import { expect, test, type Page } from '@playwright/test'

import type { TranscriptWord } from '../src/api/clips'
import { openProject } from './helpers'

// The tests change the same clips, so they use different ones where it matters.

const saved = (page: Page) =>
  expect(page.getByRole('status').filter({ hasText: /^Opgeslagen$/ })).toBeVisible()
const clip = (page: Page, position: number) =>
  page.getByRole('list', { name: 'Clips, de beste eerst' }).getByRole('button').nth(position)
async function choose(page: Page, position: number) {
  await clip(page, position).click()
  await expect(clip(page, position)).toHaveAttribute('aria-current', 'true')
}
const transcript = (page: Page) => page.getByRole('region', { name: 'Transcript' })
const word = (page: Page, text: string) =>
  transcript(page).getByRole('button', { name: text, exact: true }).first()
const preview = (page: Page) => page.getByRole('region', { name: 'Voorbeeld van de clip' })
const caption = (page: Page) => preview(page).locator('[data-word]')
const time = (page: Page) => page.evaluate(() => document.querySelector('video')!.currentTime)

test('plays the clip with captions and stops at its end', async ({ page }) => {
  await openProject(page, 'Ondernemen zonder investeerder')
  await expect.poll(() => page.evaluate(() => document.querySelector('video')?.readyState)).toBe(4)

  await page.keyboard.press('Space')
  await expect(preview(page).locator('[data-active]')).toHaveText('IEDEREEN')
  await expect(page.getByRole('button', { name: 'Pauzeren' })).toBeVisible()
  await expect(preview(page).locator('[data-active]')).not.toHaveText('IEDEREEN')
  await page.keyboard.press('Space')

  await word(page, 'niets.').click()
  await page.getByRole('button', { name: 'Afspelen' }).click()
  await expect(page.getByRole('button', { name: 'Afspelen' })).toBeVisible()
  // The last word ends at 24.6 seconds.
  expect(await time(page)).toBeCloseTo(24.6, 0)
})

test('shows the frame of the export, without gliding through a cut', async ({ page }) => {
  await openProject(page, 'Ondernemen zonder investeerder')
  const shift = () =>
    page.evaluate(() => new DOMMatrix(getComputedStyle(document.querySelector('video')!).transform).e)
  // The person stands on the left before 12 seconds, and on the right after that.
  await word(page, 'klant').click()
  await expect.poll(() => time(page)).toBeLessThan(13)
  const left = await page.evaluate(() => {
    const video = document.querySelector('video')!
    return video.getBoundingClientRect().width
  })
  await word(page, 'Heel').click()
  const before = await shift()
  await word(page, 'euro').click()
  expect(before - (await shift())).toBeGreaterThan(left * 0.2)
})

test('trims by word, by keyboard, and by dragging, and undoes it', async ({ page }) => {
  await openProject(page, 'Ondernemen zonder investeerder')
  await choose(page, 2)
  const start = page.getByRole('slider', { name: 'Begin van de clip' })
  const first = await start.getAttribute('aria-valuetext')

  await word(page, 'mensen').click()
  await page.getByRole('button', { name: 'Begin hier' }).click()
  await expect(start).not.toHaveAttribute('aria-valuetext', first!)
  await saved(page)

  await page.keyboard.press('Control+z')
  await expect(start).toHaveAttribute('aria-valuetext', first!)
  await page.keyboard.press('Control+Shift+z')
  await expect(start).not.toHaveAttribute('aria-valuetext', first!)
  await page.getByRole('button', { name: 'Ongedaan maken' }).click()
  await expect(start).toHaveAttribute('aria-valuetext', first!)

  await start.focus()
  await page.keyboard.press('Shift+ArrowRight')
  await expect(start).not.toHaveAttribute('aria-valuetext', first!)
  await page.getByRole('button', { name: 'Ongedaan maken' }).click()

  const end = page.getByRole('slider', { name: 'Einde van de clip' })
  const last = await end.getAttribute('aria-valuetext')
  const box = (await end.boundingBox())!
  await page.mouse.move(box.x + 6, box.y + 20)
  await page.mouse.down()
  await page.mouse.move(box.x - 60, box.y + 20, { steps: 5 })
  await page.mouse.up()
  await expect(end).not.toHaveAttribute('aria-valuetext', last!)
  await saved(page)
  // Loaded from the backend again, the trim is still there.
  const trimmed = await end.getAttribute('aria-valuetext')
  await page.reload()
  await expect(end).toHaveAttribute('aria-valuetext', trimmed!)
})

test('corrects a word everywhere, and Tab goes on to the next', async ({ page }) => {
  await openProject(page, 'Podcast aflevering 12')
  await word(page, 'eerste').dblclick()
  await page.getByRole('textbox', { name: 'Woord corrigeren' }).fill('Beste')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('textbox', { name: 'Woord corrigeren' })).toHaveValue('klant')
  // Letters that are shortcuts elsewhere are just letters here.
  await page.keyboard.type('axio')
  await page.keyboard.press('Enter')
  await expect(clip(page, 0)).toContainText('Nieuw')
  await expect(caption(page)).toHaveText(['MIJN', 'BESTE', 'AXIO', 'BETAALDE'])

  // Empty leaves the word out of the captions.
  await word(page, 'axio').dblclick()
  await page.getByRole('textbox', { name: 'Woord corrigeren' }).fill('')
  await page.keyboard.press('Enter')
  await word(page, 'Beste').click()
  // The silence it leaves behind starts a new caption, the same as in the export.
  await expect(caption(page)).toHaveText(['MIJN', 'BESTE'])
})

test('moves the frame by dragging and with the arrow keys', async ({ page }) => {
  await openProject(page, 'Podcast aflevering 12')
  await choose(page, 1)
  await page.getByText('Zelf kiezen').click()
  const picture = page.getByRole('group', { name: 'Kader verschuiven' })
  const shift = () =>
    page.evaluate(() => new DOMMatrix(getComputedStyle(document.querySelector('video')!).transform).e)

  const before = await shift()
  const box = (await picture.boundingBox())!
  await page.mouse.move(box.x + 100, box.y + 200)
  await page.mouse.down()
  await page.mouse.move(box.x + 160, box.y + 200, { steps: 4 })
  await page.mouse.up()
  expect((await shift()) - before).toBeCloseTo(60, 0)

  const dragged = await shift()
  await picture.focus()
  await page.keyboard.press('ArrowRight')
  await expect.poll(shift).toBeLessThan(dragged)
  await saved(page)
})

test('approves, exports, and shows the file', async ({ page }) => {
  await openProject(page, 'Podcast aflevering 12')
  await choose(page, 2)
  await page.keyboard.press('x')
  await expect(clip(page, 2)).toContainText('Afgewezen')
  await page.getByRole('button', { name: 'Goedkeuren' }).click()
  await expect(clip(page, 2)).toContainText('Goedgekeurd')
  await page.getByRole('button', { name: 'Clip exporteren' }).click()
  await expect(page.getByRole('progressbar')).toBeVisible()
  // A real export, on a computer that may be busy.
  await expect(clip(page, 2)).toContainText('Geëxporteerd', { timeout: 50_000 })
  await expect(page.getByRole('button', { name: /^Toon in/ })).toBeVisible()
})

test('keeps edits when saving fails, and when the user leaves', async ({ page }) => {
  await openProject(page, 'Ondernemen zonder investeerder')
  await choose(page, 3)
  const title = page.getByRole('textbox', { name: 'Titel van de clip' })
  await page.route('**/api/clips/*', (route) =>
    route.request().method() === 'PATCH'
      ? route.fulfill({ status: 500, json: { detail: { code: 'internal', message: '' } } })
      : route.fallback(),
  )
  await title.fill('Eerst mislukt')
  await expect(page.getByRole('alert')).toContainText('nog niet opgeslagen')
  await page.getByRole('link', { name: '← Projecten' }).click()
  await page.getByRole('link', { name: 'Ondernemen zonder investeerder' }).click()
  await choose(page, 3)
  await expect(title).toHaveValue('Eerst mislukt')
  await page.unroute('**/api/clips/*')
  await page.getByRole('button', { name: 'Opnieuw opslaan' }).click()
  await saved(page)

  // Leaving right after an edit saves it as well.
  await title.fill('Daarna gelukt')
  await Promise.all([
    page.waitForResponse((response) => response.request().method() === 'PATCH'),
    page.getByRole('link', { name: '← Projecten' }).click(),
  ])
  await page.reload()
  await page.getByRole('link', { name: 'Ondernemen zonder investeerder' }).click()
  await expect(clip(page, 3)).toContainText('Daarna gelukt')
})

test('is controlled with the keyboard, with a list of the keys', async ({ page }) => {
  await openProject(page, 'Ondernemen zonder investeerder')
  await page.keyboard.press('ArrowDown')
  await expect(clip(page, 1)).toHaveAttribute('aria-current', 'true')
  await page.keyboard.press('?')
  const help = page.getByRole('dialog', { name: 'Sneltoetsen' })
  await expect(help).toBeVisible()
  await page.keyboard.press('ArrowDown')
  await page.keyboard.press('Escape')
  await expect(help).toBeHidden()
  await expect(clip(page, 1)).toHaveAttribute('aria-current', 'true')
})

test('waits for a copy that the player can show', async ({ page }) => {
  let asked = 0
  await page.route('**/media', (route) =>
    asked++ ? route.fallback() : route.fulfill({ json: { video_url: null, progress: 0.4 } }),
  )
  await openProject(page, 'Ondernemen zonder investeerder')
  await expect(page.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '40')
  await expect(page.locator('video')).toBeVisible()
})

test('stays quick with three hours of transcript', async ({ page }) => {
  const words: TranscriptWord[] = Array.from({ length: 30_000 }, (_, index) => {
    const text = index % 12 === 11 ? `einde${index}.` : `woord${index}`
    return { index, text, original: text, start: index * 0.36, end: index * 0.36 + 0.3 }
  })
  await page.route(/\/words\?/, (route) => route.fulfill({ json: words }))
  await page.goto('/#/projects')
  await page.getByRole('link', { name: 'Ondernemen zonder investeerder' }).click()
  // Only plain selectors from here: Playwright itself needs seconds to work out the
  // roles and names of so many elements.
  await page.locator('[data-at="5"]').waitFor()
  await page.locator('[aria-label="Afspelen"]').click()

  const longest = await page.evaluate(async () => {
    let previous = performance.now()
    let worst = 0
    document.querySelector<HTMLElement>('[data-at="40"]')!.click()
    for (let i = 0; i < 90; i++) {
      await new Promise(requestAnimationFrame)
      worst = Math.max(worst, performance.now() - previous)
      previous = performance.now()
    }
    return worst
  })
  // Generous, because test machines are slow.
  expect(longest).toBeLessThan(700)
})

test('says so when automatic framing is not possible', async ({ page }) => {
  await page.route('**/crop-path', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ json: { ...(await response.json()), warning: 'faces_unavailable' } })
  })
  await openProject(page, 'Ondernemen zonder investeerder')
  const panel = page.getByRole('region', { name: 'Kader' })
  await expect(panel.getByRole('status')).toContainText('kan nu geen gezichten zoeken')

  await panel.getByText('Midden', { exact: true }).click()
  await expect(panel.getByRole('status')).toHaveCount(0)
  await panel.getByText('Automatisch', { exact: true }).click()
  await expect(panel.getByRole('status')).toContainText('kan nu geen gezichten zoeken')
  // A request can still be under way when the test ends.
  await page.unrouteAll({ behavior: 'ignoreErrors' })
})
