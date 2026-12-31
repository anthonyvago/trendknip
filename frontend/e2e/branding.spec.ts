import { execFileSync } from 'node:child_process'
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { expect, test, type Page, type TestInfo } from '@playwright/test'

import { saveSettings } from './backend'
import type { CaptionScene } from './captions-page'
import { openProject } from './helpers'
import { TITLE_START_S, type LogoLook } from '../src/features/editor/branding/layout'
import type { Frame } from '../src/features/editor/captions/layout'
import { toClip, toSource, type Cut } from '../src/features/editor/clipTime'
import { captionWords } from '../src/features/editor/words'

const folder = mkdtempSync(join(tmpdir(), 'trendknip-logo-'))

async function openDrawing(page: Page, frame: Frame) {
  await page.goto('/e2e/captions.html')
  await page.waitForFunction(() => 'showCaption' in window)
  await page.setViewportSize(frame)
}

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
/** Part of the frame height, the same as for captions (captions.spec.ts). */
const TOLERANCE = 0.0075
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

/**
 * Where the logo and every line of text are. Edges and not a share of different pixels:
 * versions of libass and browsers round differently, and small letters that move by one
 * or two pixels already differ in more than 2% of the picture.
 */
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
      /** The edges of each run of rows with bright letters: left, top, right, bottom. */
      const lines = (picture: ImageData) => {
        const found: number[][] = []
        for (let y = 0; y < picture.height; y++) {
          let [left, right] = [Infinity, -1]
          for (let x = 0; x < picture.width; x++) {
            const at = (y * picture.width + x) * 4
            const [r, g, b] = [picture.data[at]!, picture.data[at + 1]!, picture.data[at + 2]!]
            if (Math.max(r, g, b) < 170 || pink(r, g, b)) continue
            left = Math.min(left, x)
            right = x
          }
          if (right < 0) continue
          const last = found.at(-1)
          // Accents and dots stand loose from their line.
          if (last && y - last[3]! <= 6) {
            last[0] = Math.min(last[0]!, left)
            last[2] = Math.max(last[2]!, right)
            last[3] = y
          } else found.push([left, y, right, y])
        }
        return found
      }
      return {
        logo: [area(a!, pink), area(b!, pink)],
        all: [area(a!, drawn), area(b!, drawn)],
        lines: [lines(a!), lines(b!)],
      }
    },
    [shown.toString('base64'), exported.toString('base64')],
  )
}

interface Moment {
  name: string
  style: string
  title: string
  titleAtStart?: boolean
  words?: typeof SPOKEN
  cuts?: Cut[]
  /** In the time of the clip. */
  time?: number
  position: number | null
  logo: readonly [number, number]
  look: Omit<LogoLook, 'width' | 'height'> & { opacity: number }
}

/** Draws one moment in the browser and in an export, and expects the same. Returns the lines. */
async function expectSamePicture(page: Page, info: TestInfo, frame: Frame, moment: Moment) {
  const { name, title, position, look, words = SPOKEN, cuts = [], time = 0.74 } = moment
  const styles = await page.evaluate(() => window.captionStyles())
  const style = styles.find((item) => item.id === moment.style)!
  const picture = await drawLogo(page, name, moment.logo[0], moment.logo[1])
  const { opacity, ...place } = look
  const titleAtStart = moment.titleAtStart ?? false
  // As in the player: the video knows its own time, and the clip follows from that.
  const timeline = { start: 0, end: 60, cuts }
  const scene: CaptionScene = {
    style,
    words: captionWords(
      words.map((word) => ({ ...word, original: word.text })),
      { start_word: 0, end_word: Infinity, word_edits: {} },
      timeline,
    ),
    time: toClip(timeline, toSource(timeline, time)),
    position,
    frame,
    branding: {
      logo: { url: picture.url, opacity, look: { ...place, width: picture.width, height: picture.height } },
      title,
      titleAtStart,
    },
  }
  await page.evaluate((next) => window.showCaption(next), scene)
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(100)
  const shown = await page.screenshot({ clip: { x: 0, y: 0, ...frame } })
  const exported = execFileSync('uv', ['run', '--no-sync', 'python', 'tests/brand_frame.py'], {
    cwd: '../backend',
    input: JSON.stringify({
      style: style.id,
      title,
      title_s: titleAtStart ? TITLE_START_S : null,
      position,
      time,
      cuts,
      ...frame,
      words: words.map(({ text, start, end }) => ({ text, start, end })),
      logo: { file: picture.file, ...look },
    }),
    maxBuffer: 1e8,
  })
  // As files, so that a failed run in CI keeps them.
  writeFileSync(info.outputPath(`${name}-editor.png`), shown)
  writeFileSync(info.outputPath(`${name}-export.png`), exported)

  const { logo, all, lines } = await compare(page, shown, exported)
  const expectSame = (mine: number[], theirs: number[], tolerance: number) =>
    mine.forEach((side, i) =>
      expect(Math.abs(side - theirs[i]!), `${name}: ${mine} and ${theirs}`).toBeLessThanOrEqual(tolerance),
    )
  expectSame(logo[0]!, logo[1]!, 3)
  expectSame(all[0]!, all[1]!, frame.height * TOLERANCE)
  expect(lines[0]!.length, name).toBe(lines[1]!.length)
  // Letters outside the caption fonts come from the computer, and differ in height.
  if (name !== 'hebrew') {
    lines[0]!.forEach((line, i) => expectSame(line, lines[1]![i]!, frame.height * TOLERANCE))
  }
  return lines[0]!
}

for (const frame of FRAMES) {
  test(`logo and title are the same in the export, ${frame.width}x${frame.height}`, async ({ page }, info) => {
    await openDrawing(page, frame)
    for (const scene of SCENES) {
      const lines = await expectSamePicture(page, info, frame, scene)
      expect(lines.length, scene.name).toBeGreaterThan(1)
    }
  })
}

test('a title and removed pauses go together', async ({ page }, info) => {
  const frame = { width: 1080, height: 1920 }
  await openDrawing(page, frame)
  const scene = {
    style: 'clean_lower',
    title: 'Mijn titel',
    titleAtStart: true,
    // Two pauses of two seconds. Without them the last word starts after 4.5 seconds.
    words: [
      { index: 0, text: 'Eerst', start: 0, end: 1 },
      { index: 1, text: 'daarna', start: 3.2, end: 4 },
      { index: 2, text: 'uitzonderlijk', start: 6.2, end: 7 },
      { index: 3, text: 'laat', start: 8.5, end: 9 },
    ],
    cuts: [
      { start_s: 1.1, end_s: 3.1 },
      { start_s: 4.1, end_s: 6.1 },
    ],
    // The captions stand where the title would be.
    position: 0.8,
    logo: [300, 100] as const,
    look: { size: 0.2, margin: 0.02, corner: 'top-left' as const, opacity: 1 },
  }
  const at = (name: string, time: number) => expectSamePicture(page, info, frame, { ...scene, name, time })

  const first = await at('before a cut', 0.5)
  // The pause is gone, so the words before and after it are one caption.
  const joined = await at('after a cut', 1.5)
  expect(joined).toEqual(first)
  expect(joined).toHaveLength(2)
  // Eight seconds into the video, but not yet four into the clip.
  expect(await at('title', 3.9)).toHaveLength(1)
  expect(await at('after the title', 4.1)).toHaveLength(0)
  expect(await at('last word', 4.6)).toHaveLength(1)
})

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
