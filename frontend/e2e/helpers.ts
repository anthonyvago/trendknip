import { expect, type Page } from '@playwright/test'

import { home } from '../playwright.config'

/** Answers the next file dialog, see api/bridge.ts. The files come from tests/e2e_projects.py. */
export const chooseFile = (page: Page, name: string) =>
  page.once('dialog', (dialog) => void dialog.accept(filePath(name)))

export const filePath = (name: string) => `${home}/e2e/${name}`

export async function openProject(page: Page, title: string) {
  await page.goto('/#/projects')
  await page.getByRole('link', { name: title }).click()
  await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
  await expect(page.getByRole('list').first()).toBeVisible()
}
