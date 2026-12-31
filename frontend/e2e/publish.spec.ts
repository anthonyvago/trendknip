import { expect, test, type Page } from '@playwright/test'

import { callApi } from './backend'

/*
 * The app is real up to the address of Postiz, where a local stand-in answers
 * (backend/tests/fake_postiz.py). `/api/test/publish` prepares it and shows what
 * arrived there (backend/tests/e2e_seed_publish.py).
 */
const ZONE = 'Europe/Amsterdam'
test.use({ timezoneId: ZONE, locale: 'nl-NL' })

const api = <T = void>(page: Page, method: string, path: string, data?: unknown) =>
  callApi<T>(page.request, method, path, data)

const KEY = '/settings/secrets/postiz_api_key'

interface InPostiz {
  posts: { channel: string; state: string; date: string; text: string; settings: string }[]
  uploads: number
}
const inPostiz = (page: Page) => api<InPostiz>(page, 'GET', '/test/publish')
const states = async (page: Page) =>
  (await inPostiz(page)).posts.map(({ channel, state }) => `${channel} ${state}`)
const cut = (page: Page, call: string, phase: 'received' | 'handled') =>
  api(page, 'POST', '/test/publish/cut', { call, phase })

test.beforeEach(async ({ page }) => {
  await api(page, 'POST', '/test/publish')
  await api(page, 'PUT', KEY, { value: 'test-key-0123456789' })
  await api(page, 'PUT', '/settings', { general: { language: 'nl' } })
})

// Leaves nothing behind for the tests of other screens.
test.afterEach(async ({ page }) => {
  await api(page, 'DELETE', '/test/publish')
  await api(page, 'DELETE', KEY)
})

const plan = (page: Page) => page.getByRole('complementary', { name: 'Wat gaat er gebeuren' })
const card = (page: Page, channel: string) =>
  page.getByRole('article', { name: new RegExp(`, ${channel}$`) })
const status = (page: Page, channel: string) =>
  card(page, channel).getByRole('status').first()
const calendarDay = (page: Page) => page.getByRole('gridcell', { selected: true })

/** `days` from now in the time zone of the test, as the date field wants it. */
const dateIn = (days: number) =>
  new Intl.DateTimeFormat('sv-SE', { timeZone: ZONE }).format(Date.now() + days * 86_400_000)

async function open(page: Page, clips: string, ...channels: string[]) {
  await page.goto(`/#/publish?clips=${clips}`)
  // Only the hash changes, so an earlier choice stays in view until the app has read this one.
  await expect(page).toHaveURL(/#\/publish$/)
  for (const name of channels) await page.getByRole('checkbox', { name }).check()
}

/** The card in the results hides but stays in the page, so wait until it is out of view. */
async function showInCalendar(page: Page) {
  await page.getByRole('button', { name: 'Bekijk in de kalender' }).click()
  await expect(page.getByRole('grid')).toBeVisible()
}

async function schedule(page: Page, day: string, time: string) {
  await plan(page).getByRole('radio', { name: 'Inplannen' }).check()
  await plan(page).getByLabel('Datum').fill(day)
  await plan(page).getByLabel('Tijd').fill(time)
}

async function postNow(page: Page, action: string) {
  await plan(page).getByRole('radio', { name: 'Nu plaatsen' }).check()
  await plan(page).getByRole('button', { name: action }).click()
  await page.getByRole('dialog').getByRole('button', { name: action }).click()
}

async function expectNoSidewaysScrolling(page: Page) {
  const main = page.getByRole('main')
  expect(await main.evaluate((area) => area.scrollWidth - area.clientWidth)).toBe(0)
}

test('explains Postiz after posting by hand, and still saves files without a key', async ({ page }) => {
  await api(page, 'DELETE', KEY)
  await page.goto('/')
  await page.getByRole('link', { name: 'Publiceren' }).click()

  await expect(page.getByText('Automatisch plaatsen met Postiz (hoeft niet)')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Postiz instellen' })).toHaveAttribute(
    'href',
    '#/settings/postiz',
  )
  await page.getByRole('button', { name: 'Clip exporteren: Schuren zonder stof' }).click()
  await expect(
    page.getByRole('button', { name: 'Bestand tonen: Schuren zonder stof' }),
  ).toBeVisible({ timeout: 30_000 })
})

test('says what to do when Postiz refuses the key', async ({ page }) => {
  await api(page, 'PUT', KEY, { value: 'an-old-key' })
  await open(page, 'publish-bench')
  await expect(page.getByRole('alert')).toContainText('Postiz accepteert je sleutel niet.')
  await expect(page.getByRole('alert').getByRole('link')).toHaveAttribute(
    'href',
    '#/settings/postiz',
  )

  await api(page, 'PUT', KEY, { value: 'test-key-0123456789' })
  await page.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(page.getByRole('checkbox', { name: 'Mijn kanaal' })).toBeEnabled()
})

test('prepares a draft for two channels, one with its own text', async ({ page }) => {
  await open(page, 'publish-bench')
  await expect(page.getByRole('checkbox', { name: /goede werkbank/ })).toBeChecked()
  await expect(page.getByRole('checkbox', { name: 'Oude pagina' })).toBeDisabled()
  await expect(page.getByText('Opnieuw verbinden nodig')).toBeVisible()
  await expect(page.getByText('TrendKnip kan nog niet op Threads plaatsen')).toBeVisible()

  await page.getByRole('checkbox', { name: 'Mijn kanaal' }).check()
  await page.getByRole('checkbox', { name: 'mijntiktok' }).check()
  await expect(plan(page).getByRole('radio', { name: 'Concept' })).toBeChecked()
  await expect(plan(page)).toContainText('Alleen jij (privé)')

  const shared = page.getByLabel('Tekst', { exact: true }).first()
  await expect(shared).toHaveValue('Bouw je eigen werkbank.')
  await expect(page.getByLabel('Hashtags').first()).toHaveValue('#werkplaats')
  await page.getByLabel('Hashtags').first().fill('hout <b>werkbank')

  await page.getByRole('button', { name: 'Aanpassen: tekst voor mijntiktok' }).click()
  await page.getByRole('button', { name: 'Voorstel voor TikTok invullen' }).click()
  // TikTok has no title, so its suggestion starts with it.
  const own = page.getByLabel('Tekst', { exact: true }).nth(1)
  await expect(own).toHaveValue('Zo werkt een goede werkbank\n\nBouw je eigen werkbank.')
  await own.fill('Maten & tips: 2 < 3 👍')
  await page.getByRole('textbox', { name: 'Hashtags' }).nth(1).fill('')

  await page.getByRole('button', { name: '2 concepten klaarzetten' }).click()
  await expect(page.getByText('Er is nog niets online geplaatst.')).toBeVisible()
  await expect(card(page, 'Mijn kanaal')).toContainText('Er is niets online geplaatst')

  const { posts, uploads } = await inPostiz(page)
  expect(uploads).toBe(1)
  expect(posts.map(({ channel, state, text }) => ({ channel, state, text }))).toEqual([
    {
      channel: 'ch-youtube',
      state: 'DRAFT',
      text: 'Bouw je eigen werkbank.\n\n#hout #bwerkbank',
    },
    { channel: 'ch-tiktok', state: 'DRAFT', text: 'Maten & tips: 2 < 3 👍' },
  ])
  expect(JSON.parse(posts[0]!.settings)).toMatchObject({
    title: 'Zo werkt een goede werkbank',
    type: 'private',
  })
  expect(JSON.parse(posts[1]!.settings)).toMatchObject({
    privacy_level: 'SELF_ONLY',
    comment: false,
    duet: false,
    stitch: false,
  })
})

test('shows every problem next to its field before anything is sent', async ({ page }) => {
  await open(page, 'publish-glue,publish-wood', 'Mijn kanaal', 'mijntiktok')

  const wood = page.getByRole('article', { name: 'Welk hout kies je?' })
  const credit = wood.getByRole('region', { name: 'Bronvermelding' })
  await expect(credit).toContainText('Bron: Open Atelier, CC BY')
  await expect(credit.getByRole('button')).toBeHidden()
  await expect(wood.getByLabel('Tekst', { exact: true })).toHaveValue('Eiken of vuren?')
  await page.getByLabel('Hoe wil je plaatsen?').selectOption('Naar je TikTok-app, daar zelf afmaken')

  const glue = page.getByRole('article', { name: 'Drie fouten met houtlijm' })
  await glue.getByLabel('Titel').fill('')
  await glue.getByLabel('Tekst', { exact: true }).fill('a'.repeat(2100))
  await expect(glue).toContainText('Te lang voor mijntiktok: maximaal 2.000 tekens.')
  await glue.getByLabel('Tekst', { exact: true }).fill('2 < 3')

  await plan(page).getByRole('radio', { name: 'Inplannen' }).check()
  await page.getByRole('button', { name: '4 berichten inplannen' }).click()
  await expect(plan(page).getByLabel('Datum')).toBeFocused()
  await expect(plan(page)).toContainText('Kies een datum en een tijd.')

  await schedule(page, dateIn(-1), '12:00')
  await expect(plan(page)).toContainText('Dit moment is al voorbij')
  await schedule(page, dateIn(2), '12:00')

  await expect(plan(page)).toContainText('Nog 5 punten te regelen. Er is niets verstuurd.')
  await expect(page.getByText('De video van deze clip is weg.').first()).toBeVisible()
  await expect(glue).toContainText('Mijn kanaal heeft een titel nodig.')
  await expect(glue).toContainText('Mijn kanaal accepteert de tekens < en > niet.')
  await expect(page.getByText('Zo is je verplichte bronvermelding niet te zien.').first()).toBeVisible()
  const contribution = page.getByLabel('Wat voeg je zelf toe?')
  await expect(contribution).toHaveAttribute('aria-invalid', 'true')

  // The file is gone for good, so this clip cannot go along.
  await page.getByRole('checkbox', { name: /houtlijm/ }).uncheck()
  await page.getByLabel('Hoe wil je plaatsen?').selectOption('Direct op je profiel')
  await contribution.fill('Mijn commentaar bij elke stap.')
  await expect(plan(page).getByRole('alert')).toBeHidden()
  await expect(page.locator('[aria-invalid="true"]')).toHaveCount(0)
  expect(await inPostiz(page)).toMatchObject({ posts: [], uploads: 0 })

  await page.getByRole('button', { name: '2 berichten inplannen' }).click()
  await expect(page.getByText('Alles staat klaar in Postiz.')).toBeVisible()
  const { posts } = await inPostiz(page)
  expect(posts.map(({ text }) => text.includes('Bron: Open Atelier, CC BY'))).toEqual([true, true])
})

test('fills in the credit that was agreed with the maker', async ({ page }) => {
  await open(page, 'publish-chair', 'Mijn bedrijf')
  await page.getByLabel('Wat voeg je zelf toe?').fill('Mijn uitleg per stap.')
  const credit = page.getByRole('region', { name: 'Bronvermelding' })
  await credit.getByRole('button', { name: 'Invullen' }).click()
  await credit.getByLabel('Naam of link van de maker').fill('Stoel van <Jan> de Boer')
  await credit.getByRole('button', { name: 'Opslaan' }).click()
  await expect(credit).toContainText('Stoel van Jan de Boer')

  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
  expect((await inPostiz(page)).posts[0]!.text).toContain('Stoel van Jan de Boer')
})

test('reminds of what the user wanted to add, and leaves the answer to them', async ({ page }) => {
  await page.goto('/#/projects/publish-permission')
  await expect(page.getByText('Wat je zelf zou toevoegen: je eigen stem.')).toBeVisible()
  await page.goto('/#/projects/publish-own')
  await expect(page.getByRole('heading', { name: 'Werkbank bouwen, deel 1' })).toBeVisible()
  await expect(page.getByText('Video van een ander.')).toHaveCount(0)

  await open(page, 'publish-chair', 'Mijn bedrijf')
  const answer = page.getByLabel('Wat voeg je zelf toe?')
  await expect(answer).toHaveValue('')
  await page.getByRole('button', { name: 'Dit overnemen' }).click()
  await expect(answer).toHaveValue('je eigen stem')
})

test('starts from a clip in the editor', async ({ page }) => {
  await page.goto('/#/projects/publish-cc')
  await page.getByRole('main').getByRole('link', { name: 'Publiceren' }).click()
  await expect(page.getByRole('checkbox', { name: /Welk hout/ })).toBeChecked()
})

test('exports a clip first when that was not done yet', async ({ page }) => {
  await open(page, 'publish-sand', 'Mijn bedrijf')
  await expect(page.getByText('Exporteren gaat vanzelf bij het versturen')).toBeVisible()
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Bezig')
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept', { timeout: 30_000 })
  expect(await inPostiz(page)).toMatchObject({ uploads: 1 })
})

test('does not retry with a clip that was changed, but offers to prepare it again', async ({
  page,
}) => {
  await api(page, 'POST', '/test/publish/refuse', { message: 'Account suspended' })
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Mislukt')
  await api(page, 'PATCH', '/clips/publish-bench', { start_word: 2 })

  const failed = card(page, 'Mijn bedrijf')
  await failed.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(failed).toContainText('De clip is gewijzigd of het bestand is weg.')
  await failed.getByRole('link', { name: 'Clip opnieuw klaarzetten' }).click()
  await expect(page.getByLabel('Tekst', { exact: true })).toHaveValue(/Bouw je eigen werkbank/)
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept', { timeout: 30_000 })
  expect(await states(page)).toEqual(['ch-linkedin DRAFT'])
})

test('schedules in local time and shows it in the calendar', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn kanaal')
  await schedule(page, dateIn(3), '18:05')
  await expect(plan(page)).toContainText(/Online op .* om 18:05/)
  await expect(plan(page)).toContainText(ZONE)
  await page.getByRole('button', { name: 'Bericht inplannen' }).click()
  await expect(card(page, 'Mijn kanaal')).toContainText('Gaat online op')

  const [post] = (await inPostiz(page)).posts
  expect(post?.state).toBe('QUEUE')
  expect(new Date(post!.date).toLocaleString('sv-SE', { timeZone: ZONE })).toBe(
    `${dateIn(3)} 18:05:00`,
  )

  await showInCalendar(page)
  const chosen = calendarDay(page)
  await expect(chosen).toContainText('18:05')
  await expect(chosen).toHaveAccessibleName(/, 1 bericht\b/)

  await chosen.focus()
  await page.keyboard.press('ArrowLeft')
  await expect(chosen).toBeFocused()
  await expect(chosen).toHaveAccessibleName(/, 0 berichten/)
  await expect(card(page, 'Mijn kanaal')).toBeHidden()
  await page.keyboard.press('ArrowRight')
  await expect(card(page, 'Mijn kanaal')).toBeVisible()

  await page.getByRole('button', { name: 'Week' }).click()
  await expect(page.getByRole('gridcell')).toHaveCount(7)
  await expect(chosen).toContainText('Zo werkt een goede werkbank')

  await page.getByRole('button', { name: 'Verwijderen: bericht op Mijn kanaal' }).click()
  const dialog = page.getByRole('dialog', { name: 'Bericht verwijderen?' })
  await expect(dialog).toContainText('Het wordt niet geplaatst.')
  await dialog.getByRole('button', { name: 'Verwijderen' }).click()
  await expect(card(page, 'Mijn kanaal')).toBeHidden()
  await expect(chosen).toHaveAccessibleName(/, 0 berichten/)
  expect(await states(page)).toEqual([])
})

test('removes a post only here when Postiz cannot be asked', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')

  await cut(page, 'DELETE /posts', 'received')
  await page.getByRole('button', { name: 'Verwijderen: bericht op Mijn bedrijf' }).click()
  const dialog = page.getByRole('dialog', { name: 'Bericht verwijderen?' })
  await dialog.getByRole('button', { name: 'Verwijderen' }).click()
  await expect(dialog).toContainText('Postiz is niet bereikbaar.')
  await expect(dialog).toContainText('blijft het daar gepland')
  await dialog.getByRole('button', { name: 'Alleen uit deze lijst halen' }).click()
  await expect(card(page, 'Mijn bedrijf')).toBeHidden()
  expect(await states(page)).toEqual(['ch-linkedin DRAFT'])
})

test('posts now only after naming the channels', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn kanaal', 'mijn.insta')
  await page.getByLabel('Wie kan de video zien?').selectOption('Iedereen (openbaar)')
  await plan(page).getByRole('radio', { name: 'Nu plaatsen' }).check()

  const submit = plan(page).getByRole('button', { name: '2 berichten nu plaatsen' })
  await submit.click()
  const dialog = page.getByRole('dialog', { name: 'Nu online plaatsen?' })
  await expect(dialog).toContainText('Mijn kanaal · YouTube')
  await expect(dialog).toContainText('Iedereen (openbaar)')
  await expect(dialog).toContainText('mijn.insta · Instagram')
  // Enter without reading must not post anything.
  await expect(dialog.getByRole('button', { name: 'Terug' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(dialog).toBeHidden()
  expect(await inPostiz(page)).toMatchObject({ posts: [], uploads: 0 })

  await submit.click()
  await dialog.getByRole('button', { name: '2 berichten nu plaatsen' }).click()
  await expect(page.getByText('Of ze online staan, is nog niet bevestigd.')).toBeVisible()
  expect(await states(page)).toEqual(['ch-youtube QUEUE', 'ch-instagram QUEUE'])
})

test('links to a published post, and works in the smallest window', async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 640 })
  await open(page, 'publish-bench', 'Mijn kanaal')
  await schedule(page, dateIn(2), '17:30')
  await expectNoSidewaysScrolling(page)
  await postNow(page, 'Bericht nu plaatsen')
  await expect(status(page, 'Mijn kanaal')).toHaveText('Onderweg')

  const url = 'https://www.youtube.com/watch?v=x'
  await api(page, 'POST', '/test/publish/release', { url })
  await page.getByRole('link', { name: 'Kalender' }).click()
  await expect(status(page, 'Mijn kanaal')).toHaveText('Geplaatst')
  await expectNoSidewaysScrolling(page)

  await page.context().route('https://www.youtube.com/**', (route) => route.fulfill({ body: 'ok' }))
  const opened = page.waitForEvent('popup')
  await page.getByRole('button', { name: 'Bericht openen' }).click()
  await expect(await opened).toHaveURL(url)

  await page.getByRole('button', { name: 'Verwijderen: bericht op Mijn kanaal' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Op Mijn kanaal blijft het online staan.')
  await dialog.getByRole('button', { name: 'Alleen uit deze lijst halen' }).click()
  await expect(card(page, 'Mijn kanaal')).toBeHidden()
  expect(await states(page)).toEqual(['ch-youtube PUBLISHED'])
})

test('stacks in a narrow or zoomed window', async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 800 })
  await open(page, 'publish-bench,publish-wood', 'Mijn kanaal', 'mijntiktok')
  await schedule(page, dateIn(2), '17:30')
  await expectNoSidewaysScrolling(page)
  await page.getByRole('link', { name: 'Kalender' }).click()
  await expect(page.getByRole('grid')).toBeVisible()
  await expectNoSidewaysScrolling(page)
})

test('keeps the other channels when one fails, and retries without a duplicate', async ({
  page,
}) => {
  await api(page, 'POST', '/test/publish/refuse', { message: 'Account suspended' })
  await open(page, 'publish-bench', 'mijn.insta', 'Mijn bedrijf')
  await page.getByRole('button', { name: '2 concepten klaarzetten' }).click()

  await expect(page.getByText('Eén bericht vraagt je aandacht.')).toBeVisible()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
  const instagram = card(page, 'mijn.insta')
  await expect(instagram).toContainText('Postiz weigert dit bericht.')
  await expect(instagram).toContainText('kijkt eerst of het bericht al in Postiz staat')
  await instagram.getByText('Melding van Postiz of het platform').click()
  await expect(instagram).toContainText('Account suspended')

  await instagram.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(status(page, 'mijn.insta')).toHaveText('Concept')
  expect(await states(page)).toEqual(['ch-linkedin DRAFT', 'ch-instagram DRAFT'])
  expect((await inPostiz(page)).uploads).toBe(1)
})

test('explains the hourly limit and continues later', async ({ page }) => {
  await api(page, 'POST', '/test/publish/limit', { posts: 1 })
  await open(page, 'publish-bench', 'mijn.insta', 'Mijn bedrijf')
  await page.getByRole('button', { name: '2 concepten klaarzetten' }).click()

  const linkedin = card(page, 'Mijn bedrijf')
  await expect(linkedin).toContainText('een beperkt aantal berichten per uur')
  await expect(linkedin).toContainText('Dat kan weer vanaf')
  // Nothing the app says to itself is shown as if Postiz said it.
  await expect(linkedin.getByText('Melding van Postiz')).toBeHidden()

  await api(page, 'POST', '/test/publish/limit', { posts: null })
  await linkedin.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
  expect(await states(page)).toEqual(['ch-instagram DRAFT', 'ch-linkedin DRAFT'])
  expect((await inPostiz(page)).uploads).toBe(1)
})

test.describe('when the connection breaks while posting', () => {
  /** The post arrived or not, and the app could not find out which. */
  async function postIntoTheUnknown(page: Page, arrived: boolean) {
    await cut(page, 'POST /posts', arrived ? 'handled' : 'received')
    await cut(page, 'GET /posts', 'received')
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await postNow(page, 'Bericht nu plaatsen')
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onduidelijk')
    await expect(card(page, 'Mijn bedrijf')).toContainText('dan kan het er dubbel komen')
    await expect(
      card(page, 'Mijn bedrijf').getByRole('button', { name: 'Opnieuw proberen' }),
    ).toBeHidden()
  }
  const choose = (page: Page, choice: string) =>
    card(page, 'Mijn bedrijf').getByRole('button', { name: choice }).click()

  test('finds the post when asking again', async ({ page }) => {
    await postIntoTheUnknown(page, true)
    await choose(page, 'Status opnieuw opvragen')
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onderweg')
    expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
  })

  test('says so when Postiz does not show the post', async ({ page }) => {
    await postIntoTheUnknown(page, false)
    await choose(page, 'Status opnieuw opvragen')
    await expect(card(page, 'Mijn bedrijf')).toContainText('Postiz geeft nog geen zekerheid.')
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onduidelijk')
  })

  test('never deletes a post that the user says is there', async ({ page }) => {
    await postIntoTheUnknown(page, true)
    await choose(page, 'Het staat er al')
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onderweg')
    await expect(card(page, 'Mijn bedrijf')).toContainText('Gevonden in Postiz.')
    expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
  })

  test('takes it off the list when only the user can see it', async ({ page }) => {
    await postIntoTheUnknown(page, false)
    await choose(page, 'Het staat er al')
    const dialog = page.getByRole('dialog', { name: 'Bericht uit deze lijst halen?' })
    await expect(dialog).toContainText('kan dit bericht niet vinden in Postiz')
    await dialog.getByRole('button', { name: 'Alleen uit deze lijst halen' }).click()
    await expect(card(page, 'Mijn bedrijf')).toBeHidden()
    expect(await states(page)).toEqual([])
  })

  test('does not send again what turns out to be there', async ({ page }) => {
    await postIntoTheUnknown(page, true)
    await choose(page, 'Het staat er niet, opnieuw versturen')
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onderweg')
    expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
  })

  test('sends again after a last question, once', async ({ page }) => {
    await postIntoTheUnknown(page, false)
    await choose(page, 'Het staat er niet, opnieuw versturen')
    const dialog = page.getByRole('dialog', { name: 'Weet je zeker dat het er niet staat?' })
    await expect(dialog.getByRole('button', { name: 'Terug' })).toBeFocused()
    expect(await states(page)).toEqual([])
    await dialog.getByRole('button', { name: 'Het staat er niet' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onderweg')
    expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
  })
})

test.describe('asks for every risk of trying again by itself', () => {
  const dialog = (page: Page, name: string) => page.getByRole('dialog', { name })
  const retry = (page: Page, channel: string) =>
    card(page, channel).getByRole('button', { name: 'Opnieuw proberen' }).click()

  test('a doubtful post that is also too late', async ({ page }) => {
    await cut(page, 'POST /posts', 'received')
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await schedule(page, dateIn(1), '12:00')
    await page.getByRole('button', { name: 'Bericht inplannen' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onduidelijk')
    await api(page, 'POST', '/test/publish/age', { moments: ['scheduled_at'] })

    const tryAgain = async () => {
      await card(page, 'Mijn bedrijf').getByRole('button', { name: 'Het staat er niet' }).click()
      const sure = dialog(page, 'Weet je zeker dat het er niet staat?')
      await expect(sure).not.toContainText('direct online')
      await sure.getByRole('button', { name: 'Het staat er niet' }).click()
      const late = dialog(page, 'Nu online plaatsen?')
      await expect(late).toContainText('Het geplande moment is voorbij.')
      await expect(late.getByRole('button', { name: 'Terug' })).toBeFocused()
      return late
    }
    await (await tryAgain()).getByRole('button', { name: 'Terug' }).click()
    await expect(page.getByRole('dialog')).toBeHidden()
    expect(await states(page)).toEqual([])

    await (await tryAgain()).getByRole('button', { name: 'Bericht nu plaatsen' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onderweg')
    expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
  })

  test('a post that someone deleted in Postiz', async ({ page }) => {
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
    await api(page, 'DELETE', '/test/publish/posts')
    await showInCalendar(page)
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Mislukt')

    await retry(page, 'Mijn bedrijf')
    const again = dialog(page, 'Het bericht opnieuw maken?')
    expect(await states(page)).toEqual([])
    await again.getByRole('button', { name: 'Opnieuw maken' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
    expect(await states(page)).toEqual(['ch-linkedin DRAFT'])
  })

  test('posting now, long after it failed', async ({ page }) => {
    await api(page, 'POST', '/test/publish/refuse', { message: 'Account suspended' })
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await postNow(page, 'Bericht nu plaatsen')
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Mislukt')
    await api(page, 'POST', '/test/publish/age', { moments: ['failed_at'] })

    await retry(page, 'Mijn bedrijf')
    const now = dialog(page, 'Nu online plaatsen?')
    await expect(now).toContainText('Je wilde dit bericht eerder direct plaatsen.')
    expect(await states(page)).toEqual([])
    await now.getByRole('button', { name: 'Bericht nu plaatsen' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onderweg')
    expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
  })
})

test('does not retry next to another post of the same clip', async ({ page }) => {
  await api(page, 'POST', '/test/publish/refuse', { message: 'Account suspended' })
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Mislukt')

  await page.getByRole('button', { name: 'Nieuw bericht klaarzetten' }).click()
  await page.getByRole('checkbox', { name: /goede werkbank/ }).check()
  await schedule(page, dateIn(4), '09:15')
  await page.getByRole('button', { name: 'Bericht inplannen' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Ingepland')

  await page.getByRole('link', { name: 'Kalender' }).click()
  const failed = card(page, 'Mijn bedrijf')
  await failed.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(failed).toContainText('Deze clip is al onderweg naar dit kanaal')
  await failed.getByRole('button', { name: 'Bekijk het andere bericht' }).click()
  await expect(calendarDay(page)).toContainText('09:15')
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Ingepland')
  expect(await states(page)).toEqual(['ch-linkedin QUEUE'])
})

test('does not pretend to take back what is online by now', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn kanaal')
  await postNow(page, 'Bericht nu plaatsen')
  await expect(status(page, 'Mijn kanaal')).toHaveText('Onderweg')
  await api(page, 'POST', '/test/publish/release', { url: 'https://www.youtube.com/watch?v=x' })

  await page.getByRole('button', { name: 'Verwijderen: bericht op Mijn kanaal' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Verwijderen' }).click()
  await expect(dialog).toContainText('Dit bericht staat al online.')
  await expect(status(page, 'Mijn kanaal')).toHaveText('Geplaatst')
  await dialog.getByRole('button', { name: 'Alleen uit deze lijst halen' }).click()
  await expect(card(page, 'Mijn kanaal')).toBeHidden()
  expect(await states(page)).toEqual(['ch-youtube PUBLISHED'])
})

test('keeps unfinished work when visiting another screen', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await page.getByLabel('Tekst', { exact: true }).fill('Nog niet klaar.')
  await page.getByRole('link', { name: 'Kalender' }).click()
  await page.getByRole('link', { name: 'Projecten' }).click()
  await page.getByRole('link', { name: 'Publiceren' }).click()
  await expect(page.getByLabel('Tekst', { exact: true })).toHaveValue('Nog niet klaar.')
})

test.describe('edits a post that exists', () => {
  const text = (page: Page) => page.getByLabel('Tekst', { exact: true })
  const edit = (page: Page) =>
    card(page, 'Mijn bedrijf').getByRole('link', { name: 'Wijzigen: bericht op Mijn bedrijf' })
  const texts = async (page: Page) => (await inPostiz(page)).posts.map((post) => post.text)

  test('that Postiz refused, with the text and the reason in view', async ({ page }) => {
    await api(page, 'POST', '/test/publish/refuse', { message: 'Account suspended' })
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await text(page).fill('Mijn eigen tekst.')
    await page.getByRole('textbox', { name: 'Hashtags' }).fill('#hout')
    await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Mislukt')
    await expect(card(page, 'Mijn bedrijf')).toContainText('Mijn eigen tekst.')

    await edit(page).click()
    await expect(page.getByRole('heading', { name: 'Bericht wijzigen' })).toBeFocused()
    await expect(page.getByRole('main')).toContainText('Account suspended')
    await expect(text(page)).toHaveValue('Mijn eigen tekst.')
    await expect(page.getByRole('textbox', { name: 'Hashtags' })).toHaveValue('#hout')
    await text(page).fill('Een nettere tekst.')
    await page.getByRole('button', { name: 'Concept klaarzetten' }).click()

    await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
    expect(await texts(page)).toEqual(['Een nettere tekst.\n\n#hout'])
  })

  test('that is planned, from the calendar', async ({ page }) => {
    await open(page, 'publish-bench', 'Mijn kanaal')
    await schedule(page, dateIn(3), '18:05')
    await page.getByRole('button', { name: 'Bericht inplannen' }).click()
    await showInCalendar(page)
    const planned = card(page, 'Mijn kanaal')
    await expect(planned).toContainText('Wie ziet het: Alleen jij (privé)')
    await expect(planned).toContainText('Bouw je eigen werkbank.')

    await planned.getByRole('link', { name: /^Wijzigen/ }).click()
    await expect(plan(page).getByLabel('Datum')).toHaveValue(dateIn(3))
    await expect(plan(page).getByLabel('Tijd')).toHaveValue('18:05')
    await expect(plan(page)).toContainText('Het oude bericht verdwijnt uit Postiz.')
    await schedule(page, dateIn(4), '09:30')
    await page.getByLabel('Wie kan de video zien?').selectOption('Iedereen (openbaar)')
    await page.getByRole('button', { name: 'Bericht inplannen' }).click()

    await expect(planned).toContainText('Wie ziet het: Iedereen (openbaar)')
    const { posts } = await inPostiz(page)
    expect(posts).toHaveLength(1)
    expect(new Date(posts[0]!.date).toLocaleString('sv-SE', { timeZone: ZONE })).toBe(
      `${dateIn(4)} 09:30:00`,
    )
  })

  test('that may be there already, only after asking', async ({ page }) => {
    await cut(page, 'POST /posts', 'received')
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Onduidelijk')

    await edit(page).click()
    await text(page).fill('Een nettere tekst.')
    await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
    const dialog = page.getByRole('dialog', { name: 'Weet je zeker dat het er niet staat?' })
    await expect(dialog).toBeVisible()
    expect(await texts(page)).toEqual([])
    await dialog.getByRole('button', { name: 'Het staat er niet' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
    expect(await texts(page)).toHaveLength(1)
  })

  test('and changes nothing after cancelling', async ({ page }) => {
    await open(page, 'publish-bench', 'Mijn bedrijf')
    await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
    const before = await texts(page)
    await edit(page).click()
    await text(page).fill('Toch niet.')
    await page.getByRole('button', { name: 'Annuleren' }).click()
    await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
    expect(await texts(page)).toEqual(before)
  })
})

test('shows the exported file, and says when the clip was changed since', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn bedrijf')
  const player = page.getByLabel('Voorbeeld van Zo werkt een goede werkbank')
  await expect(player).toHaveAttribute('src', /\/media\/export\//)
  await expect(page.getByText('Dit is het bestand dat wordt geplaatst.')).toBeVisible()

  await api(page, 'PATCH', '/clips/publish-bench', { start_word: 2 })
  await page.reload()
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await expect(page.getByText(/^Gewijzigd sinds de export/)).toBeVisible()
  await expect(player).toHaveAttribute('src', /\/media\/source\//)
  await expect(page.getByRole('button', { name: /^Bestand tonen: Zo werkt/ })).toBeVisible()
  await page.getByRole('button', { name: /^Clip exporteren: Zo werkt/ }).click()
  await expect(page.getByText(/^Gewijzigd sinds de export/)).toBeHidden({ timeout: 30_000 })
  await expect(player).toHaveAttribute('src', /\/media\/export\//)
})

test('sends to the file, not to a new project, when the video is gone', async ({ page }) => {
  await open(page, 'publish-glue')
  await expect(page.getByText('Exporteren gaat vanzelf')).toBeHidden()
  await expect(page.getByText('De video van deze clip is weg.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Bestand kiezen' })).toHaveAttribute(
    'href',
    '#/projects/publish-gone',
  )
})

test('keeps the export button in view next to a long title', async ({ page }) => {
  const title = 'Zonderspatiesgeschreven'.repeat(5)
  await api(page, 'PATCH', '/clips/publish-sand', { title })
  // Changed since the export, so this row also has a button for the old file.
  await api(page, 'PATCH', '/clips/publish-bench', { title, start_word: 2 })
  for (const [width, clip] of [
    [960, 'publish-sand'],
    [1280, 'publish-sand'],
    [1280, 'publish-bench'],
  ] as const) {
    await page.setViewportSize({ width, height: 820 })
    await open(page, clip)
    const button = page.getByRole('button', { name: /^Clip exporteren/ })
    await expect(button).toBeVisible()
    const [inside, list] = [
      (await button.boundingBox())!,
      (await page.getByRole('listitem').filter({ has: button }).boundingBox())!,
    ]
    expect(inside.x + inside.width).toBeLessThanOrEqual(list.x + list.width)
    const shown = (await page.getByText('Zonderspaties').first().boundingBox())!
    expect(shown.width).toBeGreaterThan(150)
    await expectNoSidewaysScrolling(page)
  }
})

test('looks by itself whether a post is online', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn kanaal')
  await postNow(page, 'Bericht nu plaatsen')
  await expect(page.getByText('is nog niet bevestigd').first()).toBeVisible()
  await expect(
    card(page, 'Mijn kanaal').getByRole('button', { name: 'Status verversen' }),
  ).toBeVisible()
  await api(page, 'POST', '/test/publish/release', { url: 'https://www.youtube.com/watch?v=x' })
  await expect(page.getByText('Alles staat online.')).toBeVisible({ timeout: 20_000 })
})

test('leads from a draft to Postiz, and never shows it as planned', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
  await page.context().route('https://platform.postiz.com/**', (route) =>
    route.fulfill({ body: 'ok' }),
  )
  const opened = page.waitForEvent('popup')
  await page.getByRole('button', { name: 'Postiz openen' }).click()
  await expect(await opened).toHaveURL('https://platform.postiz.com/launches')

  await showInCalendar(page)
  await expect(calendarDay(page)).toContainText('Concept')
  await expect(calendarDay(page)).not.toContainText(/\d\d:\d\d/)
})

test('keeps the keyboard focus where the user continues', async ({ page }) => {
  await api(page, 'POST', '/test/publish/refuse', { message: 'Account suspended' })
  await open(page, 'publish-bench', 'Mijn bedrijf')
  await page.getByRole('button', { name: 'Concept klaarzetten' }).click()
  await card(page, 'Mijn bedrijf').getByRole('button', { name: 'Opnieuw proberen' }).focus()
  await page.keyboard.press('Enter')
  await expect(status(page, 'Mijn bedrijf')).toHaveText('Concept')
  await expect(card(page, 'Mijn bedrijf')).toBeFocused()

  await page.getByRole('button', { name: 'Bekijk in de kalender' }).focus()
  await page.keyboard.press('Enter')
  await expect(calendarDay(page)).toBeFocused()

  await page.getByRole('link', { name: 'Klaarzetten' }).click()
  await page.getByRole('button', { name: 'Nieuw bericht klaarzetten' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Clips', exact: true })).toBeFocused()
})

test('spreads a series over days, with the dates in view and changeable', async ({ page }) => {
  await open(page, 'publish-bench,publish-sand,publish-wood', 'Mijn kanaal', 'Mijn bedrijf')
  await page.getByLabel('Wat voeg je zelf toe?').fill('Mijn uitleg.')
  await schedule(page, dateIn(2), '18:05')
  const step = page.getByRole('main').locator('section', { hasText: 'Volgorde en spreiding' }).last()
  await step.getByLabel('Spreiden').selectOption('Eén per dag, zelfde tijd')
  await step.getByLabel('Dit is een serie').check()
  await step.getByRole('button', { name: 'Eerder: Schuren zonder stof' }).click()
  await expect(step.getByLabel('Datum van Schuren zonder stof')).toHaveValue(dateIn(2))
  await expect(step.getByLabel('Datum van Zo werkt een goede werkbank')).toHaveValue(dateIn(3))
  await step.getByLabel('Datum van Welk hout kies je?').fill(dateIn(-1))
  await expect(step).toContainText('Dit moment is al voorbij.')
  await step.getByLabel('Datum van Welk hout kies je?').fill(dateIn(9))
  await expect(plan(page).getByRole('listitem').filter({ hasText: '18:05' })).toHaveCount(3)
  expect((await inPostiz(page)).posts).toEqual([])

  await page.getByRole('button', { name: '6 berichten inplannen' }).click()
  await expect(page.getByText('Alles staat klaar in Postiz.')).toBeVisible({ timeout: 60_000 })
  const { posts } = await inPostiz(page)
  const local = (date: string) => new Date(date).toLocaleString('sv-SE', { timeZone: ZONE })
  expect(posts.map(({ date }) => local(date))).toEqual(
    [2, 2, 3, 3, 9, 9].map((days) => `${dateIn(days)} 18:05:00`),
  )
  expect((JSON.parse(posts[2]!.settings) as { title: string }).title).toBe(
    'Zo werkt een goede werkbank (Deel 2 van 3)',
  )
  // LinkedIn has no title, so the first line has the part.
  expect(posts[3]!.text.split('\n')[0]).toMatch(/\(Deel 2 van 3\)$/)
  expect(posts[2]!.text).not.toContain('Deel')
})

test('offers the titles of the clip', async ({ page }) => {
  await open(page, 'publish-bench', 'Mijn kanaal')
  await page.getByRole('button', { name: 'Dit wist je nog niet' }).click()
  await expect(page.getByLabel('Titel')).toHaveValue('Dit wist je nog niet')
  await expect(page.getByRole('button', { name: 'Zo werkt een goede werkbank', exact: true })).toBeVisible()
})

test('keeps figures from YouTube Studio, and compares only when there are enough', async ({
  page,
}) => {
  await api(page, 'POST', '/test/publish/many', { clips: 20 })
  await page.goto('/#/publish?view=results')
  const learned = page.getByRole('region', { name: 'Wat je eigen clips laten zien' })
  await expect(learned).toContainText('Nu zijn het er 0.')

  const viewed = (number: number) =>
    page.getByLabel(`% bekeken: Tip ${number} voor je werkplaats`, { exact: true })
  await viewed(1).fill('veel')
  await page.keyboard.press('Enter')
  await expect(viewed(2)).toBeFocused()
  await expect(viewed(1)).toHaveAttribute('aria-invalid', 'true')
  await viewed(1).fill('61,5%')
  await page.keyboard.press('Enter')
  for (let number = 2; number <= 20; number++) {
    await page.keyboard.type(String(60 + number))
    await page.keyboard.press('Enter')
  }
  await expect(learned).toContainText(
    'Clips met een score van 9,5 of hoger werden vaker bekeken in plaats van weggeswipet: 75,5% tegenover 65,5%.',
  )
  await expect(learned).toContainText('Te weinig om iets te zeggen.')
  await expect(learned).toContainText('Dit vergelijkt alleen je eigen clips')
  await page.reload()
  await expect(viewed(1)).toHaveValue('61,5')
  await expect(viewed(20)).toHaveValue('80')
})

test('shows no broken picture when the picture of a video is gone', async ({ page }) => {
  await page.route(/\/media\/thumbnail/, (route) => route.fulfill({ status: 404 }))
  await page.route('**/api/jobs', async (route) => {
    const jobs = (await (await route.fetch()).json()) as object[]
    await route.fulfill({ json: jobs.map((job) => ({ ...job, thumbnail_url: '/media/thumbnail/gone' })) })
  })
  const asked = page.waitForResponse(/\/media\/thumbnail/)
  await open(page, 'publish-bench')
  await asked
  await expect(page.getByRole('checkbox', { name: /goede werkbank/ })).toBeVisible()
  await expect(page.getByRole('main').locator('img')).toHaveCount(0)
})

const pasted = (page: Page) => page.evaluate(() => navigator.clipboard.readText())

for (const old of [false, true]) {
  test(`copies the texts without Postiz${old ? ', also in a window without a clipboard' : ''}`, async ({
    page,
    context,
  }) => {
    await context.grantPermissions(['clipboard-read'])
    if (old)
      await page.addInitScript(() => {
        // Reading stays, to see what was copied.
        Object.assign(navigator.clipboard, { writeText: () => Promise.reject(new Error()) })
      })
    await api(page, 'DELETE', KEY)
    await page.goto('/#/publish')
    const title = page.getByRole('button', { name: 'Titel kopiëren: Zo werkt een goede werkbank' })
    await title.click()
    await expect(title).toHaveText('Gekopieerd')
    expect(await pasted(page)).toBe('Zo werkt een goede werkbank')
    await expect(title).toHaveText('Titel kopiëren')

    const row = page.getByRole('listitem').filter({ has: title })
    await row.getByRole('button', { name: /^Tekst en hashtags kopiëren/ }).click()
    expect(await pasted(page)).toBe('Bouw je eigen werkbank.\n\n#werkplaats')

    // What is typed is what is copied, and it is still there later.
    await row.getByText('Teksten bekijken of aanpassen').click()
    const content = row.getByLabel('Tekst, met bronvermelding en hashtags')
    await content.fill('Mijn eigen tekst.')
    const saved = page.waitForResponse((response) => response.request().method() === 'PUT')
    await row.getByRole('button', { name: /^Tekst en hashtags kopiëren/ }).click()
    expect(await pasted(page)).toBe('Mijn eigen tekst.')
    await saved
    await page.reload()
    await row.getByText('Teksten bekijken of aanpassen').click()
    await expect(content).toHaveValue('Mijn eigen tekst.')
    await row.getByRole('button', { name: 'Voorstel van de app terugzetten' }).click()
    await expect(content).toHaveValue('Bouw je eigen werkbank.\n\n#werkplaats')

    await page.getByLabel('Teksten voor').selectOption('TikTok')
    await expect(title).toHaveCount(0)
    await page
      .getByRole('button', { name: 'Tekst en hashtags kopiëren: Zo werkt een goede werkbank' })
      .click()
    expect(await pasted(page)).toMatch(/^Zo werkt een goede werkbank\n\nBouw/)
  })
}

test('remembers what the user posted, and says when the clip changed after that', async ({
  page,
}) => {
  await api(page, 'DELETE', KEY)
  await page.goto('/#/publish')
  await page
    .getByRole('button', { name: 'Ik heb hem geplaatst: Zo werkt een goede werkbank' })
    .click()
  const dialog = page.getByRole('dialog')
  const day = dialog.getByLabel('Wanneer heb je hem geplaatst?')
  await day.fill(dateIn(1))
  await expect(dialog).toContainText('Kies vandaag of een eerdere dag.')
  await day.fill(dateIn(0))
  await dialog.getByRole('button', { name: 'Onthouden' }).click()

  const online = page.getByRole('link', { name: /^Staat op YouTube sinds/ })
  await expect(online).toBeVisible()
  await expect(page.getByText('Je hebt de clip daarna gewijzigd.')).toHaveCount(0)
  await api(page, 'PATCH', '/clips/publish-bench', { start_word: 2 })
  await page.reload()
  await expect(page.getByText('Je hebt de clip daarna gewijzigd.')).toBeVisible()

  await online.click()
  const posted = card(page, 'YouTube')
  await expect(posted).toContainText('Door jezelf geplaatst op')
  await expect(posted).toContainText('Zelf geüpload')
  await expect(page.getByRole('button', { name: 'Status verversen' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Resultaten' }).click()
  await expect(page.getByRole('row', { name: /goede werkbank/ })).toContainText('20')

  await page.goBack()
  await posted.getByRole('button', { name: /^Verwijderen/ }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Alleen uit deze lijst halen' }).click()
  await expect(posted).toHaveCount(0)
})

test('says where the exported clips are, and opens that folder', async ({ page, request }) => {
  await page.goto('/#/publish')
  const { export_folder } = await callApi<{ export_folder: { path: string } }>(
    request,
    'GET',
    '/settings',
  )
  await expect(page.getByText(export_folder.path)).toBeVisible()
  const opened = page.waitForResponse(/\/api\/exports\/folder$/)
  await page.getByRole('button', { name: 'Map openen' }).click()
  expect((await opened).status()).toBe(200)
})
