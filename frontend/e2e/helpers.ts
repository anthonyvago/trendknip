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

/** Some sections of the editor start folded. */
export async function unfold(page: Page, section: string) {
  const heading = page.getByRole('region', { name: section, exact: true }).getByRole('heading').getByRole('button')
  if ((await heading.getAttribute('aria-expanded')) === 'false') await heading.click()
  await expect(heading).toHaveAttribute('aria-expanded', 'true')
}

export async function openProject(page: Page, title: string) {
  await page.goto('/#/projects')
  await page.getByRole('link', { name: title }).click()
  await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
  await expect(page.getByRole('list').first()).toBeVisible()
}
