import { execFileSync } from 'node:child_process'

import { expect, test, type Page } from '@playwright/test'

import type { CaptionScene } from './captions-page'

/** The preview and the export must show the same caption (SPECIFICATION.md, 8.2). */

const STYLES = ['bold_pop', 'karaoke_fill', 'clean_lower', 'boxed']
const FRAMES = [
  { width: 1080, height: 1920 },
  { width: 1080, height: 1080 },
]
/** Part of the frame height. */
const TOLERANCE = 0.01

const sentence = 'Mijn allereerste opdrachtgever betaalde vijftig euro, en één zei nee.'
const words = sentence.split(' ').map((text, index) => ({
  index,
  text,
  start: index * 0.5,
  end: index * 0.5 + 0.45,
}))
/** In the second word of the first caption, and in the last caption. */
const TIMES = [0.74, 4.2]

interface Area {
  left: number
  right: number
  top: number
  bottom: number
}

/** Where the letters, the outline or box, and the accent colour are in a picture. */
async function measure(page: Page, png: Buffer, accent: string | null) {
  return page.evaluate(
    async ([data, accentHex]) => {
      const image = new Image()
      image.src = `data:image/png;base64,${data}`
      await image.decode()
      const canvas = document.createElement('canvas')
      canvas.width = image.width
      canvas.height = image.height
      const context = canvas.getContext('2d')!
      context.drawImage(image, 0, 0)
      const pixels = context.getImageData(0, 0, image.width, image.height).data
      const accent = accentHex && [1, 3, 5].map((at) => parseInt(accentHex.slice(at, at + 2), 16))

      const find = (matches: (at: number) => boolean) => {
        const area = { left: Infinity, right: -1, top: Infinity, bottom: -1 }
        for (let y = 0; y < image.height; y++) {
          for (let x = 0; x < image.width; x++) {
            if (!matches((y * image.width + x) * 4)) continue
            area.left = Math.min(area.left, x)
            area.right = Math.max(area.right, x)
            area.top = Math.min(area.top, y)
            area.bottom = Math.max(area.bottom, y)
          }
        }
        return area.right < 0 ? null : area
      }
      const brightness = (at: number) => Math.max(pixels[at]!, pixels[at + 1]!, pixels[at + 2]!)
      return {
        text: find((at) => brightness(at) > 130),
        dark: find((at) => brightness(at) < 40),
        accent: accent
          ? find((at) => accent.every((value, i) => Math.abs(pixels[at + i]! - value) < 40))
          : null,
      }
    },
    [png.toString('base64'), accent] as const,
  )
}

function expectSameArea(shown: Area | null, exported: Area | null, tolerance: number) {
  expect(shown === null).toBe(exported === null)
  if (!shown || !exported) return
  for (const side of ['left', 'right', 'top', 'bottom'] as const) {
    expect(Math.abs(shown[side] - exported[side]), side).toBeLessThanOrEqual(tolerance)
  }
}

for (const id of STYLES) {
  test(`${id} looks the same in the editor and in the export`, async ({ page }, info) => {
    await page.goto('/e2e/captions.html')
    await page.waitForFunction(() => 'showCaption' in window)
    const styles = await page.evaluate(() => window.captionStyles())
    const style = styles.find((item) => item.id === id)!

    for (const frame of FRAMES) {
      await page.setViewportSize(frame)
      for (const time of TIMES) {
        const scene: CaptionScene = { style, words, time, frame }
        await page.evaluate((next) => window.showCaption(next), scene)
        await page.evaluate(() => document.fonts.ready)
        const shown = await page.screenshot({ clip: { x: 0, y: 0, ...frame } })
        const exported = execFileSync('uv', ['run', '--no-sync', 'python', 'tests/caption_frame.py'], {
          cwd: '../backend',
          input: JSON.stringify({
            style: id,
            words: words.map(({ text, start, end }) => ({ text, start, end })),
            time,
            ...frame,
          }),
          maxBuffer: 1e8,
        })
        const name = `${id}-${frame.height}-${time}`
        await info.attach(`${name}-editor.png`, { body: shown, contentType: 'image/png' })
        await info.attach(`${name}-export.png`, { body: exported, contentType: 'image/png' })

        const [inEditor, inExport] = [
          await measure(page, shown, style.accent),
          await measure(page, exported, style.accent),
        ]
        const tolerance = frame.height * TOLERANCE
        expect(inEditor.text).not.toBeNull()
        expectSameArea(inEditor.text, inExport.text, tolerance)
        expectSameArea(inEditor.dark, inExport.dark, tolerance)
        expectSameArea(inEditor.accent, inExport.accent, tolerance)
      }
    }
  })
}
