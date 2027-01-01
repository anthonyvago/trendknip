import { expect, test } from '@playwright/test'

import { callApi } from './backend'
import { drawLogo, soundFile } from './helpers'

/* The Create screen with the real routes. Here is no AI, and no voice is downloaded, so the user brings both. */
test.use({ locale: 'nl-NL' })

test('from a prompt, an example, an own story, and an own voice to a finished video', async ({
  page,
  request,
}) => {
  test.setTimeout(180_000)
  await page.goto('/#/create')
  await page.locator('#prompt').fill('I want a Roblox video, a viral one, approximately 20 seconds')
  const line = page.getByRole('group', { name: 'Zo begrijpt de app je opdracht' })
  await expect(line).toContainText('Zelf bedacht verhaal over: Roblox')
  await expect(line.getByLabel('Aantal')).toHaveValue('1')
  await expect(line.getByLabel('Lengte')).toHaveValue('20')
  await expect(line.getByLabel('Taal')).toHaveValue('en')

  await page.getByText('Inspiratie').click()
  const { file } = await drawLogo(page, 'voorbeeld', 400, 300)
  page.once('dialog', (dialog) => void dialog.accept(file))
  await page.getByRole('button', { name: 'Bestanden kiezen' }).click()
  const colours = page.getByRole('region', { name: 'Stijl' }).getByRole('list', { name: 'Kleuren' })
  await expect(colours.getByRole('listitem').first()).toBeVisible({ timeout: 20_000 })

  // The figure comes from the code that draws the videos.
  await page.getByRole('button', { name: 'Personage maken' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.locator('img')).toBeVisible({ timeout: 20_000 })
  await dialog.getByRole('button', { name: 'Gebruiken' }).click()

  // The prompt was English, but the story is not.
  await line.getByLabel('Taal').selectOption('nl')
  await page.getByRole('button', { name: 'Zelf het verhaal schrijven of plakken' }).click()
  await page
    .getByRole('textbox', { name: 'Verhaal 1' })
    .fill('Er klopte iemand op de deur van de vuurtoren. Maar er was geen boot.')
  await page.getByRole('button', { name: 'Stem die bij de video past' }).click()
  const voices = page.getByRole('dialog', { name: 'Kies een stem' })
  await expect(voices.getByRole('radio', { name: /^Sanne/ })).toBeVisible()
  await voices.getByRole('button', { name: 'Ik spreek zelf in' }).click()
  await page.getByRole('button', { name: 'Video maken', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Je stem opnemen' })).toBeVisible({ timeout: 20_000 })

  await page.getByRole('button', { name: 'Je stem opnemen' }).click()
  page.once('dialog', (asked) => void asked.accept(soundFile('stem.wav', 8)))
  await page.getByRole('dialog').getByRole('button', { name: 'Geluidsbestand kiezen' }).click()
  const video = page.getByRole('article')
  await expect(video.getByRole('button', { name: /afspelen$/ })).toBeVisible({ timeout: 120_000 })
  await video.getByRole('button', { name: /afspelen$/ }).click()
  await expect(video.getByRole('button', { name: /pauzeren$/ })).toBeVisible()
  await video.getByRole('link', { name: /openen in de editor$/ }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible()

  const [made] = await callApi<{ id: string; options: { characters: unknown[] } }[]>(request, 'GET', '/create')
  expect(made!.options.characters).toHaveLength(1)
  await callApi(request, 'DELETE', `/create/${made!.id}`)
})
