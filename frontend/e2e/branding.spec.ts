import { execFileSync } from 'node:child_process'
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { expect, test, type Page } from '@playwright/test'

import { saveSettings } from './backend'
import type { CaptionScene } from './captions-page'
import { openProject } from './helpers'

const folder = mkdtempSync(join(tmpdir(), 'trendknip-logo-'))

/** Pictures made by the browser: a ring, so that both clear and half-clear pixels count. */
async function drawLogo(page: Page, name: string, width: number, height: number) {
  const data = await page.evaluate(
    ([w, h]) => {
      const canvas = Object.assign(document.createElement('canvas'), { width: w, height: h })
      const pen = canvas.getContext('2d')!
      pen.fillStyle = '#ff2080'
      pen.fillRect(0, 0, w!, h!)
      pen.clearRect(w! * 0.25, h! * 0.25, w! * 0.5, h! * 0.5)
      return canvas.toDataURL('image/png').split(',')[1]!
    },
    [width, height],
  )
  const file = join(folder, `${name}.png`)
  writeFileSync(file, Buffer.from(data, 'base64'))
  return { file, width, height, url: `data:image/png;base64,${data}` }
}

const say = (sentence: string) =>
  sentence.split(' ').map((text, index) => ({
    index,
    text,
    start: index * 0.5,
    end: index * 0.5 + 0.45,
  }))
const SPOKEN = say('Mijn allereerste opdrachtgever betaalde vijftig euro, en één zei nee.')
const LONG = 'Zo bouw je zonder geld en zonder investeerder een bedrijf op dat blijft bestaan '

const FRAMES = [
  { width: 1080, height: 1920 },
  { width: 1080, height: 1080 },
  { width: 1920, height: 1080 },
]
const SCENES = [
  { name: 'plain', style: 'bold_pop', title: 'Beginnen zonder geld', position: null, logo: [400, 200], look: { size: 0.2, margin: 0.02, corner: 'top-left', opacity: 1 } },
  { name: 'long', style: 'boxed', title: LONG.repeat(3), position: null, logo: [60, 600], look: { size: 0.3, margin: 0, corner: 'top-right', opacity: 0.5 } },
  // The captions stand where the title and the logo would be.
  { name: 'captions on top', style: 'karaoke_fill', title: 'Een titel', position: 0.8, logo: [900, 60], look: { size: 0.5, margin: 0.05, corner: 'top-left', opacity: 1 } },
  { name: 'hebrew', style: 'clean_lower', title: 'שלום עולם 2026 זה הכול', position: null, logo: [3, 2], look: { size: 0.1, margin: 0.1, corner: 'bottom-right', opacity: 0.8 } },
] as const

/** Share of pixels that look different, and where the logo and all else that is drawn are. */
async function compare(page: Page, shown: Buffer, exported: Buffer) {
  return page.evaluate(
    async (pictures) => {
      const [a, b] = await Promise.all(
        pictures.map(async (data) => {
          const image = new Image()
          image.src = `data:image/png;base64,${data}`
          await image.decode()
          const canvas = Object.assign(document.createElement('canvas'), { width: image.width, height: image.height })
          const pen = canvas.getContext('2d')!
          pen.drawImage(image, 0, 0)
          return pen.getImageData(0, 0, image.width, image.height)
        }),
      )
      const area = (picture: ImageData, matches: (r: number, g: number, b: number) => boolean) => {
        const found = [Infinity, Infinity, -1, -1]
        for (let at = 0; at < picture.data.length; at += 4) {
          if (!matches(picture.data[at]!, picture.data[at + 1]!, picture.data[at + 2]!)) continue
          const [x, y] = [(at / 4) % picture.width, Math.floor(at / 4 / picture.width)]
          found[0] = Math.min(found[0]!, x)
          found[1] = Math.min(found[1]!, y)
          found[2] = Math.max(found[2]!, x)
          found[3] = Math.max(found[3]!, y)
        }
        return found
      }
      const pink = (r: number, g: number, b: number) => r - g > 60 && b - g > 25
      const drawn = (r: number, g: number, b: number) => Math.max(...[r, g, b].map((c) => Math.abs(c - 0x50))) > 60
      let different = 0
      for (let at = 0; at < a!.data.length; at += 4) {
        if ([0, 1, 2].some((i) => Math.abs(a!.data[at + i]! - b!.data[at + i]!) > 60)) different++
      }
      return {
        different: different / (a!.data.length / 4),
        logo: [area(a!, pink), area(b!, pink)],
        all: [area(a!, drawn), area(b!, drawn)],
      }
    },
    [shown.toString('base64'), exported.toString('base64')],
  )
}

for (const frame of FRAMES) {
  test(`logo and title are the same in the export, ${frame.width}x${frame.height}`, async ({ page }, info) => {
    await page.goto('/e2e/captions.html')
    await page.waitForFunction(() => 'showCaption' in window)
    const styles = await page.evaluate(() => window.captionStyles())
    await page.setViewportSize(frame)
    for (const { name, style: id, title, position, logo: size, look } of SCENES) {
      const style = styles.find((item) => item.id === id)!
      const picture = await drawLogo(page, name, size[0], size[1])
      const { opacity, ...place } = look
      const scene: CaptionScene = {
        style, words: SPOKEN, time: 0.74, position, frame,
        branding: {
          logo: { url: picture.url, opacity, look: { ...place, width: picture.width, height: picture.height } },
          title, titleAtStart: false,
        },
      }
      await page.evaluate((next) => window.showCaption(next), scene)
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(100)
      const shown = await page.screenshot({ clip: { x: 0, y: 0, ...frame } })
      const exported = execFileSync('uv', ['run', '--no-sync', 'python', 'tests/brand_frame.py'], {
        cwd: '../backend',
        input: JSON.stringify({
          style: id, title, position, time: 0.74, ...frame,
          words: SPOKEN.map(({ text, start, end }) => ({ text, start, end })),
          logo: { file: picture.file, ...look },
        }),
        maxBuffer: 1e8,
      })
      await info.attach(`${name}-editor.png`, { body: shown, contentType: 'image/png' })
      await info.attach(`${name}-export.png`, { body: exported, contentType: 'image/png' })

      const result = await compare(page, shown, exported)
      for (const [mine, theirs, tolerance] of [[...result.logo, 3], [...result.all, frame.height * 0.0075]] as [number[], number[], number][]) {
        mine.forEach((side, i) => expect(Math.abs(side - theirs[i]!), `${name} ${mine} ${theirs}`).toBeLessThanOrEqual(tolerance))
      }
      expect(result.different, name).toBeLessThan(0.02)
    }
  })
}

test('choose a logo, place it, and see it in the editor and in a real export', async ({ page, request }) => {
  test.setTimeout(180_000)
  await page.goto('/#/settings/logo')
  const { file } = await drawLogo(page, 'mine', 300, 150)
  const wrong = join(folder, 'wrong.png')
  writeFileSync(wrong, '<svg xmlns="http://www.w3.org/2000/svg"/>')
  page.once('dialog', (dialog) => void dialog.accept(wrong))
  await page.getByRole('button', { name: 'Logo kiezen' }).click()
  await expect(page.getByRole('alert')).toContainText('Dit is geen PNG-bestand')
  page.once('dialog', (dialog) => void dialog.accept(file))
  await page.getByRole('button', { name: 'Logo kiezen' }).click()
  await expect(page.getByRole('img', { name: 'Je huidige logo' })).toBeVisible()

  const sample = page.getByRole('img', { name: 'Voorbeeld van je logo in een clip' }).locator('[data-logo]')
  const before = Number(await sample.getAttribute('width'))
  await page.getByRole('slider', { name: 'Grootte van het logo' }).focus()
  for (let i = 0; i < 6; i++) await page.keyboard.press('ArrowRight')
  await page.getByText('Rechtsboven', { exact: true }).click()
  await expect(page.getByText('Opgeslagen', { exact: true })).toBeVisible()
  expect(Number(await sample.getAttribute('width'))).toBeGreaterThan(before)
  await page.reload()
  await expect(page.getByRole('radio', { name: 'Rechtsboven' })).toBeChecked()

  await openProject(page, 'Ondernemen zonder investeerder')
  await page.getByRole('list', { name: 'Clips, de beste eerst' }).getByRole('button').nth(4).click()
  const preview = page.getByRole('region', { name: 'Voorbeeld van de clip' })
  const panel = page.getByRole('region', { name: 'Logo en titel' })
  await expect(preview.locator('[data-logo]')).toBeVisible()
  await panel.getByRole('switch', { name: 'Logo in deze clip' }).click()
  await expect(preview.locator('[data-logo]')).toHaveCount(0)
  await page.getByRole('button', { name: 'Ongedaan maken' }).click()
  await expect(preview.locator('[data-logo]')).toBeVisible()

  await panel.getByText('Eerste 4 tellen').click()
  await panel.getByRole('textbox', { name: 'Tekst van de titel in beeld' }).fill('Mijn titel')
  await expect(preview.getByText('MIJN', { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: /^Opgeslagen$/ })).toBeVisible()
  await page.reload()
  await expect(panel.getByRole('textbox')).toHaveValue('Mijn titel')

  await page.getByRole('button', { name: 'Goedkeuren' }).click()
  await page.getByRole('button', { name: 'Clip exporteren' }).click()
  const ready = page.getByRole('status').filter({ hasText: /^Klaar: .*mp4$/ })
  await expect(ready).toBeVisible({ timeout: 120_000 })
  // Another size makes the file outdated.
  await saveSettings(request, { branding: { logo_size: 0.4 } })
  await page.reload()
  await expect(page.getByText(/^De clip is aangepast na de export/)).toBeVisible()

  await page.goto('/#/settings/logo')
  await page.getByRole('button', { name: 'Logo weghalen' }).click()
  await expect(page.getByRole('button', { name: 'Logo kiezen' })).toBeVisible()
})
