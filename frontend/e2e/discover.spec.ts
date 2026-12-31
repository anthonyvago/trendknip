import { expect, test, type Page } from '@playwright/test'

import { searchesUsed, setYoutubeKey } from './backend'
import { fakeThumbnails } from './thumbnails'

test.use({ locale: 'nl-NL' })
test.beforeAll(({ request }) => setYoutubeKey(request))
test.beforeEach(({ page }) => fakeThumbnails(page))

const cards = (page: Page) => page.getByRole('article')
const scroller = (page: Page) => page.getByRole('main')
const scrollTop = (page: Page) => scroller(page).evaluate((main) => main.scrollTop)

async function openDiscover(page: Page) {
  await page.goto('/')
  await expect(cards(page).first()).toBeVisible()
}

/** Change what the backend reports about the feed. */
const patchStatus = (page: Page, patch: object) =>
  page.route('**/api/discover/status?**', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...(await response.json()), ...patch } })
  })
const emptyFeed = (page: Page) =>
  page.route('**/api/discover/feed?**', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { items: [], next_cursor: null, total: 0 } })
  })

test('starts with the feed and names YouTube on every card', async ({ page }) => {
  await openDiscover(page)
  await expect(page.getByRole('navigation').getByRole('link').first()).toHaveText('Ontdekken')
  const card = cards(page).first()
  await expect(card).toContainText('18:42')
  await expect(card).toContainText('geleden')
  await expect(card).toContainText('Standaardlicentie')
  await expect(card.getByRole('button', { name: /bekijken op YouTube/ })).toBeVisible()
})

test('leaves out what cannot become clips: live and very short', async ({ page }) => {
  await openDiscover(page)
  await page.getByRole('button', { name: 'Populair' }).click()
  await expect(cards(page).filter({ hasText: 'How lighthouses' }).first()).toBeVisible()
  await expect(cards(page).filter({ hasText: 'Nu live' })).toHaveCount(0)
  await expect(cards(page).filter({ hasText: 'knapperig brood' })).toHaveCount(0)
})

test('filters the list and clears the filters', async ({ page }) => {
  await openDiscover(page)
  await page.getByLabel('Licentie').selectOption({ label: 'Alleen Creative Commons' })
  await expect(cards(page).filter({ hasText: 'Standaardlicentie' })).toHaveCount(0)
  await expect(cards(page).first()).toContainText('Creative Commons')
  await page.getByRole('button', { name: 'Moestuin', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Moestuin', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('button', { name: 'Filters wissen' }).click()
  await expect(cards(page).filter({ hasText: 'Standaardlicentie' }).first()).toBeVisible()
})

test('loads more while scrolling and comes back to the same place', async ({ page }) => {
  await openDiscover(page)
  await expect(cards(page)).toHaveCount(24)
  await cards(page).last().scrollIntoViewIfNeeded()
  await expect.poll(() => cards(page).count()).toBeGreaterThan(24)

  const card = cards(page).nth(25)
  await card.scrollIntoViewIfNeeded()
  const before = await scrollTop(page)
  const title = await card.getByRole('link').innerText()
  await card.getByRole('link').click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(title)
  await expect.poll(() => scrollTop(page)).toBe(0)
  await page.getByRole('link', { name: 'Terug naar Ontdekken' }).click()
  await expect.poll(() => scrollTop(page)).toBeCloseTo(before, -1)
})

test('keeps still while reading and shows new videos when asked', async ({ page }) => {
  await openDiscover(page)
  await scroller(page).evaluate((main) => (main.scrollTop = 300))
  const card = cards(page).nth(3)
  const before = await card.boundingBox()
  await page.getByRole('button', { name: 'Nu bijwerken' }).dispatchEvent('click')
  const bar = page.getByRole('button', { name: '12 nieuwe video’s' })
  await expect(bar).toBeInViewport()
  expect(await card.boundingBox()).toEqual(before)

  await bar.click()
  await expect(bar).toBeHidden()
  await expect.poll(() => scrollTop(page)).toBe(0)
})

test('marks a video as seen only after it was in view', async ({ page }) => {
  const seen: string[][] = []
  page.on('request', (request) => {
    if (request.url().endsWith('/discover/seen')) seen.push(request.postDataJSON().video_ids)
  })
  // A fresh batch, so there is something new whatever ran before.
  await page.route('**/api/discover/feed?**', async (route) => {
    const response = await route.fetch()
    const feed = await response.json()
    for (const video of feed.items) video.is_new = true
    await route.fulfill({ response, json: feed })
  })
  await openDiscover(page)
  await expect.poll(() => seen.length, { timeout: 8_000 }).toBe(1)
  expect(seen[0]!.length).toBeGreaterThanOrEqual(3)
  expect(seen[0]!.length).toBeLessThan(10)
  await expect(cards(page).first()).toContainText('Nieuw')
})

test('hides a video and a channel in place, with undo', async ({ page }) => {
  await openDiscover(page)
  const first = page.getByRole('listitem').first()
  const size = await first.boundingBox()
  await first.getByRole('button', { name: 'Meer acties' }).click()
  await page.getByRole('menuitem', { name: 'Verbergen', exact: true }).click()
  await expect(first).toContainText('Deze video is verborgen.')
  expect(await first.boundingBox()).toEqual(size)
  await expect(first.getByRole('button', { name: 'Ongedaan maken' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(first.getByRole('link')).toBeFocused()

  await first.getByRole('button', { name: 'Meer acties' }).click()
  await page.getByRole('menuitem', { name: 'Kanaal verbergen' }).click()
  await expect(first).toContainText('Je ziet geen video’s meer van')
  await first.getByRole('button', { name: 'Ongedaan maken' }).click()
  await expect(first.getByRole('link')).toBeVisible()
})

test('keeps saved videos in their own list', async ({ page }) => {
  await openDiscover(page)
  const card = cards(page).nth(1)
  const title = await card.getByRole('link').innerText()
  await card.getByRole('button', { name: 'Bewaren' }).click()
  // Saved videos are shown whatever source or country they came from.
  await page.getByRole('button', { name: 'Ondernemen', exact: true }).click()
  await page.getByRole('button', { name: 'Bewaard', exact: true }).click()
  await expect(cards(page)).toHaveCount(1)
  await expect(page.getByLabel('Land', { exact: true })).toHaveCount(0)
  await expect(cards(page).first()).toContainText(title)
  await cards(page).first().getByRole('button', { name: 'Bewaren' }).click()
  await page.getByRole('button', { name: 'Verborgen', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Je hebt niets verborgen' })).toBeVisible()
})

test('works with only the keyboard', async ({ page }) => {
  await openDiscover(page)
  const link = (index: number) => cards(page).nth(index).getByRole('link')
  await link(0).focus()
  await page.keyboard.press('ArrowRight')
  await expect(link(1)).toBeFocused()
  await page.keyboard.press('ArrowDown')
  await expect(link(4)).toBeFocused()

  const more = cards(page).nth(4).getByRole('button', { name: 'Meer acties' })
  await more.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('menuitem').first()).toBeFocused()
  await page.keyboard.press('ArrowDown')
  await expect(page.getByRole('menuitem').nth(1)).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(more).toBeFocused()

  await link(4).focus()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/#\/discover\/.+/)
})

test('manages topics and offers a longer interval when there are too many', async ({ page }) => {
  await openDiscover(page)
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  const dialog = page.getByRole('dialog')
  for (let n = 3; n <= 10; n++) {
    await dialog.getByLabel('Zoekterm').fill(`onderwerp ${n}`)
    await page.keyboard.press('Enter')
    await expect(dialog.getByRole('button', { name: `onderwerp ${n} pauzeren` })).toBeVisible()
  }
  await dialog.getByLabel('Zoekterm').fill('zonnepanelen')
  await dialog.getByRole('button', { name: 'Onderwerp toevoegen' }).click()
  await expect(dialog.getByRole('alert')).toContainText('passen er 10 onderwerpen')
  await dialog.getByRole('button', { name: 'Elke 4 uur bijwerken en doorgaan' }).click()
  await expect(dialog.getByRole('button', { name: 'zonnepanelen pauzeren' })).toBeVisible()
  await expect(dialog.getByLabel('Lijst bijwerken')).toHaveValue('4')

  await dialog.getByRole('button', { name: 'zonnepanelen wijzigen' }).click()
  await dialog.getByLabel('Naam').fill('Zon')
  await dialog.getByRole('button', { name: 'Wijzigingen bewaren' }).click()
  await dialog.getByRole('button', { name: 'Zon pauzeren' }).click()
  await expect(dialog.getByRole('button', { name: 'Zon hervatten' })).toBeVisible()

  for (const name of ['Zon', ...Array.from({ length: 8 }, (_, n) => `onderwerp ${n + 3}`)]) {
    await dialog.getByRole('button', { name: `${name} verwijderen`, exact: true }).click()
    await dialog.getByRole('button', { name: 'Verwijderen', exact: true }).first().click()
    await expect(dialog.getByText(name, { exact: true })).toHaveCount(0)
  }
  await dialog.getByLabel('Lijst bijwerken').selectOption('3')
  await expect(dialog.getByLabel('Lijst bijwerken')).toHaveValue('3')
})

test('follows a channel by its name', async ({ page }) => {
  await openDiscover(page)
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  await page.getByRole('button', { name: 'Kanalen', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Kanaal', { exact: true }).fill('https://www.youtube.com/@groendichtbij')
  await dialog.getByRole('button', { name: 'Kanaal volgen' }).click()
  await expect(dialog.getByRole('button', { name: 'Groen Dichtbij pauzeren' })).toBeVisible()
  await dialog.getByRole('button', { name: 'Klaar' }).click()

  const chip = page.getByRole('button', { name: 'Groen Dichtbij', exact: true })
  await chip.click()
  await expect(cards(page).first()).toContainText('Groen Dichtbij')
  await expect(cards(page).filter({ hasText: 'Waterwerken' })).toHaveCount(0)
  await cards(page).first().getByRole('button', { name: 'Meer acties' }).click()
  await page.getByRole('menuitem', { name: 'Kanaal niet meer volgen' }).click()
  await expect(chip).toHaveCount(0)
})

test('explains a channel that does not exist', async ({ page }) => {
  await openDiscover(page)
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  await page.getByRole('button', { name: 'Kanalen', exact: true }).click()
  await page.getByLabel('Kanaal', { exact: true }).fill('bestaat niet')
  await page.getByRole('button', { name: 'Kanaal volgen' }).click()
  await expect(page.getByRole('alert')).toContainText('Dit kanaal is niet gevonden')
})

test('says what to do without a key', async ({ page }) => {
  await patchStatus(page, { has_key: false, last_synced_at: null })
  await emptyFeed(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Zie wat er nu populair is' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'YouTube-sleutel instellen' })).toBeVisible()
})

test('keeps the list when offline or out of searches', async ({ page }) => {
  await patchStatus(page, { last_error: 'offline' })
  await openDiscover(page)
  await expect(page.getByText(/Je bent offline. Dit is de lijst van/)).toBeVisible()
  await page.unroute('**/api/discover/status?**')
  await patchStatus(page, { last_error: 'quota_exceeded' })
  await page.reload()
  await expect(page.getByText(/Bijwerken kan weer vanaf/)).toBeVisible()
  await expect(cards(page).first()).toBeVisible()
})

test('shows a video in the official player', async ({ page }) => {
  await openDiscover(page)
  await cards(page).first().getByRole('link').click()
  await expect(page.locator('iframe').contentFrame().locator('iframe')).toHaveAttribute(
    'src',
    /^https:\/\/www\.youtube-nocookie\.com\/embed\//,
  )
  await expect(page.getByRole('button', { name: 'Bekijk op YouTube' })).toBeVisible()
  await expect(page.getByText('Standaard YouTube-licentie')).toBeVisible()

  await page.goto('/#/discover/unknown0000')
  await expect(page.getByRole('heading', { name: 'Deze video is er niet meer' })).toBeVisible()
})

test('brings the bookmark back with a hidden video', async ({ page }) => {
  await openDiscover(page)
  const card = page.getByRole('listitem').nth(2)
  const title = await card.getByRole('link').innerText()
  const bookmark = card.getByRole('button', { name: 'Bewaren' })
  const hide = async () => {
    await card.getByRole('button', { name: 'Meer acties' }).click()
    await page.getByRole('menuitem', { name: 'Verbergen', exact: true }).click()
    await expect(card).toContainText('Deze video is verborgen.')
  }
  await bookmark.click()
  await hide()
  await card.getByRole('button', { name: 'Ongedaan maken' }).click()
  await expect(bookmark).toHaveAttribute('aria-pressed', 'true')

  await hide()
  await page.getByRole('button', { name: 'Verborgen', exact: true }).click()
  await cards(page).filter({ hasText: title }).getByRole('button', { name: 'Meer acties' }).click()
  await page.getByRole('menuitem', { name: 'Weer tonen', exact: true }).click()
  await page.getByRole('button', { name: 'Bewaard', exact: true }).click()
  await expect(cards(page)).toContainText([title])
  await cards(page).first().getByRole('button', { name: 'Bewaren' }).click()
})

test('starts a fresh list when the window has been open for a day', async ({ page }) => {
  await page.clock.install()
  await openDiscover(page)
  const asOf = (url: string) => Date.parse(new URL(url).searchParams.get('as_of') ?? '')
  const opened = Date.now()
  const renewed = page.waitForRequest(
    (request) =>
      request.url().includes('/discover/feed?') && asOf(request.url()) > opened + 24 * 3_600_000,
  )
  await page.clock.fastForward('25:00:00')
  await renewed
  await expect(cards(page).first()).toBeVisible()
})

test('asks for new videos with the filters of the list', async ({ page }) => {
  await openDiscover(page)
  const asked = page.waitForRequest((request) => {
    const params = new URL(request.url()).searchParams
    return (
      request.url().includes('/discover/status?') &&
      params.get('license') === 'creativeCommon' &&
      params.get('days') === '7'
    )
  })
  await page.getByLabel('Periode').selectOption('7')
  await page.getByLabel('Licentie').selectOption('creativeCommon')
  await asked
})

test('never loses the keyboard focus', async ({ page }) => {
  await openDiscover(page)
  const focusIsSomewhere = () =>
    expect.poll(() => page.evaluate(() => document.activeElement !== document.body)).toBe(true)

  const sync = page.getByRole('button', { name: 'Nu bijwerken' })
  await sync.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText(/^Bijgewerkt/)).toBeVisible()
  await expect(sync).toBeFocused()

  await page.getByLabel('Periode').selectOption('7')
  await page.getByRole('button', { name: 'Filters wissen' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByLabel('Land', { exact: true })).toBeFocused()

  // The dialog with topics.
  const open = page.getByRole('button', { name: '+ Onderwerp' })
  await open.focus()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog')
  const query = dialog.getByLabel('Zoekterm')
  await expect(query).toBeFocused()
  await page.keyboard.type('focus')
  await page.keyboard.press('Enter')
  const button = (action: string) => dialog.getByRole('button', { name: `focus ${action}` })
  await expect(button('pauzeren')).toBeVisible()
  await expect(query).toBeFocused()

  await button('pauzeren').focus()
  await page.keyboard.press('Enter')
  await expect(button('hervatten')).toBeFocused()
  await button('wijzigen').focus()
  await page.keyboard.press('Enter')
  await expect(dialog.getByLabel('Naam')).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(button('wijzigen')).toBeFocused()
  await button('verwijderen').focus()
  await page.keyboard.press('Enter')
  await dialog.getByRole('button', { name: 'Annuleren' }).focus()
  await page.keyboard.press('Enter')
  await expect(button('verwijderen')).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(dialog.getByRole('button', { name: 'Verwijderen', exact: true }).last()).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(button('verwijderen')).toHaveCount(0)
  // On a row next to it. Which one that is depends on the topics other tests left.
  await expect(dialog.locator('[data-action="pause"]:focus')).toHaveCount(1)
  await page.keyboard.press('Escape')
  await expect(open).toBeFocused()

  // To a video and back.
  const video = cards(page).nth(4).getByRole('link')
  await video.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('link', { name: 'Terug naar Ontdekken' })).toBeVisible()
  await focusIsSomewhere()
  await page.getByRole('link', { name: 'Terug naar Ontdekken' }).focus()
  await page.keyboard.press('Enter')
  await expect(video).toBeFocused()
})

test('lets the popular list follow the country of the settings', async ({ page }) => {
  await openDiscover(page)
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Populair', exact: true }).click()
  const edit = dialog.getByRole('button', { name: /^Populair.* wijzigen$/ })
  const row = dialog.getByRole('listitem')
  const save = async (category: string) => {
    await edit.click()
    await row.getByLabel('Categorie').selectOption({ label: category })
    const sent = page.waitForRequest((request) => request.method() === 'PATCH')
    await row.getByRole('button', { name: 'Wijzigingen bewaren' }).click()
    expect((await sent).postDataJSON().params).not.toHaveProperty('region')
    await expect(edit).toBeVisible()
  }
  await save('Music')
  await save('Elke categorie')
})

test('shows a changed list by itself once it is there', async ({ page }) => {
  await openDiscover(page)
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Kanalen', exact: true }).click()
  await dialog.getByLabel('Kanaal', { exact: true }).fill('@waterwerken')
  const asked = Date.now()
  const renewed = page.waitForRequest((request) => {
    const url = new URL(request.url())
    return url.pathname.endsWith('/feed') && Date.parse(url.searchParams.get('as_of')!) > asked
  })
  await dialog.getByRole('button', { name: 'Kanaal volgen' }).click()
  await renewed

  await dialog.getByRole('button', { name: 'Waterwerken verwijderen' }).click()
  await dialog.getByRole('button', { name: 'Verwijderen', exact: true }).click()
  await expect(dialog.getByRole('button', { name: 'Waterwerken pauzeren' })).toHaveCount(0)
})

test('stands still when the user asked for less motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.route('**/api/discover/feed?**', () => undefined)
  await page.goto('/')
  await expect(page.getByLabel('Video’s laden').locator('div').first()).toHaveCSS(
    'animation-iteration-count',
    '1',
  )
})

test('goes from an empty feed to adding an own video', async ({ page }) => {
  await patchStatus(page, { has_key: false, last_synced_at: null })
  await emptyFeed(page)
  await page.goto('/')
  const dialog = page.waitForEvent('dialog')
  await page.getByRole('button', { name: 'Eigen video gebruiken' }).click({ noWaitAfter: true })
  await (await dialog).dismiss()
  await expect(page).toHaveURL(/#\/projects$/)
  await expect(page.getByRole('heading', { level: 1, name: 'Projecten' })).toBeVisible()
  // Only once: not again after a reload.
  let asked = false
  page.on('dialog', (again) => {
    asked = true
    void again.dismiss()
  })
  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Projecten' })).toBeVisible()
  expect(asked).toBe(false)
})

test('says that a topic is already there, without searching again', async ({ page, request }) => {
  await openDiscover(page)
  const used = await searchesUsed(request)
  await page.getByRole('button', { name: '+ Onderwerp' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Zoekterm').fill('MOESTUIN')
  await page.keyboard.press('Enter')
  await expect(dialog.getByText('Moestuin staat er al.')).toBeVisible()
  await expect(dialog.getByLabel('Zoekterm')).toBeFocused()
  expect(await searchesUsed(request)).toBe(used)
})

test('gives every card its own names for screen readers', async ({ page }) => {
  await openDiscover(page)
  for (const action of ['Meer acties', 'bewaren']) {
    const names = await cards(page)
      .getByRole('button', { name: action })
      .evaluateAll((buttons) => buttons.map((button) => button.getAttribute('aria-label')))
    expect(names.length).toBeGreaterThan(10)
    expect(new Set(names).size).toBe(names.length)
  }
})
