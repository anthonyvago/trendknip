import { expect, test, type Page } from '@playwright/test'

import { addOwnChannel, callApi, deleteOwnChannels, saveSettings, setYoutubeKey } from './backend'
import { fakeThumbnails } from './thumbnails'

test.use({ locale: 'nl-NL' })
test.beforeEach(async ({ page, request }) => {
  await setYoutubeKey(request)
  await fakeThumbnails(page)
})
test.afterEach(async ({ request }) => {
  await deleteOwnChannels(request)
  await saveSettings(request, { general: { onboarding_done: true } })
  await setYoutubeKey(request)
})

const cards = (page: Page) => page.getByRole('article')
const NOTE = 'YouTube geeft sinds 1 oktober 2026 minder bereik'
const own = (page: Page) => page.getByRole('radio', { name: 'Het is mijn eigen video' })
const start = (page: Page) => page.getByRole('button', { name: 'Highlights zoeken' })

test('shows the own channel first, one click away from the question of rights', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Mijn video’s', exact: true }).click()
  await page.getByLabel('Je eigen kanaal').fill('@groendichtbij')
  await page.getByRole('button', { name: 'Mijn video’s tonen' }).click()
  await expect(cards(page).first()).toContainText('Nog geen clips')
  await expect(page.getByText(NOTE)).toHaveCount(0)

  // From now on, Discover opens here.
  await page.reload()
  await expect(cards(page).first()).toContainText('Nog geen clips')

  await cards(page).first().getByRole('link', { name: /^Clips maken van/ }).click()
  await expect(own(page)).toBeFocused()
  await expect(own(page)).not.toBeChecked()
  await expect(page.getByText('Deze video staat op jouw kanaal Groen Dichtbij.')).toBeVisible()
  await expect(start(page)).toBeDisabled()
  await page.keyboard.press('Space')
  await expect(start(page)).toBeEnabled()
  await expect(page.getByText('Wat voeg je zelf toe?')).toHaveCount(0)
})

test('offers a file and a link just as clearly without a key', async ({ page, request }) => {
  await setYoutubeKey(request, null)
  await page.goto('/#/discover')
  await page.getByRole('button', { name: 'Mijn video’s', exact: true }).click()
  await expect(page.getByLabel('Je eigen kanaal')).toHaveCount(0)
  const main = page.getByRole('main')
  await expect(main.getByRole('button', { name: 'YouTube-sleutel instellen' })).toBeVisible()
  await expect(main.getByRole('button', { name: 'Link plakken' }).last()).toBeVisible()
  await main.getByRole('button', { name: 'Eigen video gebruiken' }).click()
  await expect(page).toHaveURL(/projects/)
})

test('the steps for a key and the question of rights fit in a narrow window', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 480, height: 800 })
  await saveSettings(request, { general: { onboarding_done: false } })
  await page.goto('/#/welcome/youtube')
  const link = page.getByRole('button', { name: 'Pagina met sleutels openen' })
  await link.scrollIntoViewIfNeeded()
  const box = (await link.boundingBox())!
  expect(box.x + box.width).toBeLessThanOrEqual(480)

  await saveSettings(request, { general: { onboarding_done: true } })
  await addOwnChannel(request, '@groendichtbij')
  await page.goto('/#/discover')
  await page.reload()
  await page.getByRole('link', { name: /^Clips maken van/ }).first().click()
  await expect(own(page)).toBeFocused()
  await expect(own(page)).toBeInViewport()
  await expect(page.getByRole('radio', { name: 'Ik heb toestemming' })).toBeInViewport()
})

test('a followed channel can be marked as the own one', async ({ page, request }) => {
  const { id } = await addOwnChannel(request, '@groendichtbij')
  await callApi(request, 'PATCH', `/discover/sources/${id}`, { own: false })
  await page.goto('/')
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  await page.getByRole('button', { name: 'Kanalen', exact: true }).click()
  const mark = page.getByRole('button', { name: 'Groen Dichtbij is mijn eigen kanaal' })
  await expect(mark).toHaveAttribute('aria-pressed', 'false')
  await mark.click()
  await expect(mark).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('button', { name: 'Klaar', exact: true }).click()
  await page.getByRole('button', { name: 'Mijn video’s', exact: true }).click()
  await expect(cards(page).first()).toContainText('Nog geen clips')
})

test('asks what the user adds to a video of someone else, without insisting', async ({ page }) => {
  await page.goto('/')
  // Once in the list of ideas, and nowhere else on the screen.
  await expect(page.getByText(NOTE)).toHaveCount(1)
  await page.getByRole('button', { name: 'Bewaard', exact: true }).click()
  await expect(page.getByText(NOTE)).toHaveCount(0)
  await page.getByRole('button', { name: 'Ideeën', exact: true }).click()

  await cards(page).first().getByRole('link').first().click()
  await expect(page.getByText('Waarom mag je deze video gebruiken?')).toBeVisible()
  await expect(page.getByText(NOTE)).toHaveCount(0)
  await page.getByRole('radio', { name: 'Ik heb toestemming' }).check()
  await expect(page.getByText(NOTE)).toHaveCount(1)
  await page.getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 6 mei')
  await expect(start(page)).toBeEnabled()

  const nothing = page.getByRole('checkbox', { name: 'Nog niets' })
  const voice = page.getByRole('checkbox', { name: 'Mijn eigen stem' })
  await nothing.check()
  await voice.check()
  await expect(nothing).not.toBeChecked()
  const saved = page.waitForRequest((request) => request.url().endsWith('/source'))
  await page.route('**/source', (route) => route.abort())
  await start(page).click()
  expect((await saved).postDataJSON()).toEqual({
    basis: 'permission',
    note: 'Mail van 6 mei',
    contribution: ['voice'],
  })
})
