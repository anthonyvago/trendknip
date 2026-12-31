import { expect, test } from '@playwright/test'

import { callApi } from './backend'
import { drawLogo } from './helpers'

/* The Create screen with the real routes. Here is no AI and no voice, so the user brings both. */
test.use({ locale: 'nl-NL' })

test('from a prompt, an example, and an own story to the question for a voice', async ({
  page,
  request,
}) => {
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

  await page.getByRole('button', { name: 'Zelf het verhaal schrijven of plakken' }).click()
  await page
    .getByRole('textbox', { name: 'Verhaal 1' })
    .fill('Er klopte iemand op de deur van de vuurtoren. Maar er was geen boot.')
  await page.getByRole('button', { name: 'Video maken', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Je stem opnemen' })).toBeVisible({ timeout: 20_000 })

  const [made] = await callApi<{ id: string; options: { characters: unknown[] } }[]>(request, 'GET', '/create')
  expect(made!.options.characters).toHaveLength(1)
  await callApi(request, 'DELETE', `/create/${made!.id}`)
})
