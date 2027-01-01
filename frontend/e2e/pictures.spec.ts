import { expect, test } from '@playwright/test'

import { setKey } from './backend'
import { filePath } from './helpers'

/* Where the pictures of videos from a prompt come from, with the real backend. */
test.use({ locale: 'nl-NL' })

test('own footage can be added and removed', async ({ page }) => {
  await page.goto('/#/settings/create')
  const source = page.getByRole('listitem').filter({ hasText: 'Je eigen opnames' }).first()
  const use = source.getByRole('checkbox')
  await expect(source).toContainText('Je hebt nog geen video’s toegevoegd')
  await expect(use).toBeDisabled()

  page.once('dialog', (dialog) => void dialog.accept('/nowhere/game.mp4'))
  await source.getByRole('button', { name: 'Video’s toevoegen' }).click()
  await expect(source.getByRole('alert')).toBeVisible()

  page.once('dialog', (dialog) => void dialog.accept(filePath('video.mp4')))
  await source.getByRole('button', { name: 'Video’s toevoegen' }).click()
  const list = source.getByRole('list', { name: 'Je opnames' })
  await expect(list).toContainText('video.mp4')
  await expect(source.getByRole('alert')).toBeHidden()
  // Who adds footage wants to use it.
  await expect(use).toBeChecked()
  await page.screenshot({ path: test.info().outputPath('footage.png'), fullPage: true })

  await source.getByRole('button', { name: 'Haal video.mp4 van de lijst' }).click()
  await expect(list).toBeHidden()
  await expect(source.getByRole('button', { name: 'Video’s toevoegen' })).toBeFocused()
  await use.uncheck()
  await expect(use).toBeDisabled()
})

test('a website with free videos needs a key', async ({ page, request }) => {
  await page.goto('/#/settings/create')
  const source = page.getByRole('listitem').filter({ has: page.getByRole('checkbox', { name: /^Pexels/ }) })
  await expect(source).toContainText('heeft een gratis sleutel nodig')

  await source.getByLabel('Sleutel voor Pexels').fill('an-imitated-key')
  await source.getByRole('button', { name: 'Bewaren' }).click()
  await expect(source.getByRole('checkbox')).toBeChecked()
  await expect(source).not.toContainText('Hiervoor is een gratis sleutel nodig')

  await source.getByRole('checkbox').uncheck()
  await setKey(request, 'pexels_api_key', null)
})

test('AI pictures use the key of OpenAI or Google, and let the user choose between them', async ({
  page,
  request,
}) => {
  await setKey(request, 'openai', 'an-imitated-key')
  await page.goto('/#/settings/create')
  const source = page.getByRole('listitem').filter({ hasText: 'Plaatjes van een AI' }).first()
  await expect(source).toContainText('Kost geld')
  await expect(source.getByRole('checkbox')).toBeEnabled()
  await expect(source.getByLabel('Wie de plaatjes maakt')).toBeHidden()

  await source.getByLabel('Sleutel voor Google').fill('another-imitated-key')
  await source.getByRole('button', { name: 'Bewaren' }).click()
  await source.getByLabel('Wie de plaatjes maakt').selectOption('Google')
  await expect(source.getByRole('checkbox')).not.toBeChecked()
  await page.reload()
  await expect(source.getByLabel('Wie de plaatjes maakt')).toHaveValue('gemini')

  await source.getByLabel('Wie de plaatjes maakt').selectOption('De goedkoopste met een sleutel')
  await setKey(request, 'openai', null)
  await setKey(request, 'gemini', null)
})
