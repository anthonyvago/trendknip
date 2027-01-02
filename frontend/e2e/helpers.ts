import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { expect, type Page } from '@playwright/test'

import { home } from '../playwright.config'

/** Answers the next file dialog, see api/bridge.ts. The files come from tests/e2e_projects.py. */
export const chooseFile = (page: Page, name: string) =>
  page.once('dialog', (dialog) => void dialog.accept(filePath(name)))

export const filePath = (name: string) => `${home}/e2e/${name}`

export const folder = mkdtempSync(join(tmpdir(), 'trendknip-logo-'))

/** Pictures made by the browser: a ring, so that both clear and half-clear pixels count. */
export async function drawLogo(page: Page, name: string, width: number, height: number) {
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

/** A tone as a WAV file, in the name of a recording that somebody made elsewhere. */
export function soundFile(name: string, seconds: number, volume = 0.3) {
  const rate = 16_000
  const samples = Int16Array.from({ length: rate * seconds }, (_, i) =>
    Math.round(Math.sin(i / 8) * volume * 32767),
  )
  const header = Buffer.alloc(44)
  header.write('RIFF', 0)
  header.writeUInt32LE(36 + samples.byteLength, 4)
  header.write('WAVEfmt ', 8)
  header.writeUInt32LE(16, 16)
  header.writeUInt16LE(1, 20)
  header.writeUInt16LE(1, 22)
  header.writeUInt32LE(rate, 24)
  header.writeUInt32LE(rate * 2, 28)
  header.writeUInt16LE(2, 32)
  header.writeUInt16LE(16, 34)
  header.write('data', 36)
  header.writeUInt32LE(samples.byteLength, 40)
  const file = join(folder, name)
  writeFileSync(file, Buffer.concat([header, Buffer.from(samples.buffer)]))
  return file
}

/** For tests about one clip: approving it must not open the next one. */
export const stayOnClip = (page: Page) =>
  page.addInitScript(() => localStorage.setItem('trendknip.editor.go_on', '0'))

/** Some sections of the editor start folded. */
export async function unfold(page: Page, section: string) {
  const heading = page.getByRole('region', { name: section, exact: true }).getByRole('heading').getByRole('button')
  if ((await heading.getAttribute('aria-expanded')) === 'false') await heading.click()
  await expect(heading).toHaveAttribute('aria-expanded', 'true')
}

export async function openProject(page: Page, title: string) {
  await page.goto('/#/projects')
  await page.getByRole('heading', { name: title }).getByRole('link').click()
  await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
  await expect(page.getByRole('list').first()).toBeVisible()
}
