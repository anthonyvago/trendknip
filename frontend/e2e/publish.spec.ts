import { expect, test, type Locator, type Page } from '@playwright/test'

/*
 * The publish API is the stand-in from backend/tests/e2e_publish.py. The clips
 * belong to other screens, so they are answered here.
 */
const ZONE = 'Europe/Amsterdam'
test.use({ timezoneId: ZONE, locale: 'nl-NL' })

const clip = (id: string, jobId: string, title: string, exported = true) => ({
  id,
  job_id: jobId,
  rank: 1,
  start_s: 12,
  end_s: 54,
  duration_s: 42,
  title,
  status: 'kept',
  exports: exported ? [{ id: `export-${id}`, path: `/exports/${id}.mp4`, exists: true }] : [],
})
const job = (id: string, title: string, basis: string) => ({
  id,
  status: 'done',
  clip_count: 1,
  thumbnail_url: '/media/thumb.svg',
  source: { title, rights: { basis, attribution: '' } },
})

const answers = (exported: Set<string>): Record<string, unknown> => ({
  '/api/jobs': [
    job('own', 'Werkbank bouwen, deel 1', 'own'),
    job('other', 'Open Atelier: hout kiezen', 'creative_commons'),
  ],
  '/api/jobs/own/clips': [
    clip('bench', 'own', 'Zo werkt een goede werkbank'),
    clip('publish-todo', 'own', 'Drie fouten met houtlijm', exported.has('publish-todo')),
    clip('todo-file', 'own', 'Schuren zonder stof', exported.has('todo-file')),
    { ...clip('no', 'own', 'Niet goedgekeurd'), status: 'candidate' },
  ],
  '/api/jobs/other/clips': [clip('cc', 'other', 'Welk hout kies je?')],
  '/api/jobs/own/media': { video_url: '/media/source.mp4' },
  '/api/jobs/other/media': { video_url: '/media/source.mp4' },
  '/api/exports/tasks': [{ id: 'task', status: 'done', error_code: null }],
})

const THUMBNAIL =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 9"><rect width="16" height="9" fill="#57708c"/><circle cx="8" cy="5" r="2.5" fill="#c9d6e2"/></svg>'

const api = async (page: Page, method: string, path: string, data?: unknown) => {
  const offset = Number(process.env.TK_PORT_OFFSET ?? 0)
  return page.request.fetch(`http://127.0.0.1:${8737 + offset}/api${path}`, {
    method,
    data,
    headers: { 'X-TrendKnip-Token': 'dev-token-not-secret' },
  })
}

const connect = (page: Page) =>
  api(page, 'PUT', '/settings/secrets/postiz_api_key', { value: 'test-key' })

test.beforeEach(async ({ page }) => {
  const exported = new Set<string>()
  await page.route(/\/(api\/(jobs|clips|exports)|media)\b/, async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const headers = { 'access-control-allow-origin': '*' }
    if (request.method() === 'OPTIONS') return route.continue()
    if (path === '/media/thumb.svg')
      return route.fulfill({ body: THUMBNAIL, contentType: 'image/svg+xml', headers })
    if (path.endsWith('/export')) {
      const id = path.split('/').at(-2)!
      exported.add(id)
      if (id === 'publish-todo') return route.continue()
      const task = { id: 'task', status: 'running', error_code: null }
      return route.fulfill({ status: 202, json: task, headers })
    }
    const answer = answers(exported)[path]
    return answer ? route.fulfill({ json: answer, headers }) : route.fulfill({ status: 404, headers })
  })

  await connect(page)
  await api(page, 'PUT', '/settings', { general: { language: 'nl' } })
  const everything = 'from=2000-01-01T00:00:00%2B00:00&to=2100-01-01T00:00:00%2B00:00'
  const posts = (await (await api(page, 'GET', `/publish/calendar?${everything}`)).json()) as {
    id: string
  }[]
  for (const { id } of posts) await api(page, 'DELETE', `/publish/${id}?confirmed=true`)
})

const plan = (page: Page) => page.getByRole('complementary', { name: 'Wat gaat er gebeuren' })
const card = (page: Page, channel: string) =>
  page.getByRole('article', { name: new RegExp(`, ${channel}$`) })
const channel = (page: Page, name: string) => page.getByRole('checkbox', { name })

/** `days` from now in the time zone of the test, as the date field wants it. */
const dateIn = (days: number) =>
  new Intl.DateTimeFormat('sv-SE', { timeZone: ZONE }).format(Date.now() + days * 86_400_000)

async function schedule(page: Page, day: string, time: string) {
  await plan(page).getByRole('radio', { name: 'Inplannen' }).check()
  await plan(page).getByLabel('Datum').fill(day)
  await plan(page).getByLabel('Tijd').fill(time)
}

async function expectNoSidewaysScrolling(area: Locator) {
  expect(await area.evaluate((element) => element.scrollWidth - element.clientWidth)).toBe(0)
}

test('explains Postiz and still saves files when it is not connected', async ({ page }) => {
  await api(page, 'DELETE', '/settings/secrets/postiz_api_key')
  await page.goto('/')
  await page.getByRole('link', { name: 'Publiceren' }).click()

  await expect(page.getByText('Koppel eerst Postiz')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Postiz instellen' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Kalender' })).toBeHidden()

  await page.getByRole('button', { name: 'Schuren zonder stof exporteren' }).click()
  await expect(
    page.getByRole('button', { name: 'Bestand van Schuren zonder stof tonen' }),
  ).toBeVisible()
})

test('prepares a draft by default, with its own text for one channel', async ({ page }) => {
  await page.goto('/#/publish?clips=bench')

  await expect(page.getByRole('checkbox', { name: /goede werkbank/ })).toBeChecked()
  await expect(page.getByText('Niet goedgekeurd')).toBeHidden()
  await expect(channel(page, 'Werkplaats Facebook')).toBeDisabled()
  await expect(page.getByText('Opnieuw verbinden nodig')).toBeVisible()
  await expect(page.getByText('TrendKnip kan nog niet op threads plaatsen')).toBeVisible()

  await channel(page, 'Werkplaats TV').check()
  await channel(page, '@werkplaats').check()
  await expect(plan(page).getByRole('radio', { name: 'Concept' })).toBeChecked()
  await expect(plan(page)).toContainText('Alleen jij (privé)')

  const shared = page.getByLabel('Tekst', { exact: true }).first()
  await expect(shared).toHaveValue('Voorstel voor youtube.')
  await expect(page.getByLabel('Hashtags').first()).toHaveValue('#werkplaats #hout #tips')
  await page.getByRole('button', { name: '#zelfmaken toevoegen' }).click()
  await shared.fill('Bouw je eigen werkbank.')

  await page.getByRole('button', { name: 'Tekst voor @werkplaats aanpassen' }).click()
  await page.getByRole('button', { name: 'Voorstel voor TikTok invullen' }).click()
  await expect(page.getByLabel('Tekst', { exact: true }).nth(1)).toHaveValue(
    'Voorstel voor tiktok.',
  )
  await expect(shared).toHaveValue('Bouw je eigen werkbank.')

  const sent = page.waitForRequest(
    (request) => request.url().endsWith('/api/publish') && request.method() === 'POST',
  )
  await page.getByRole('button', { name: '2 concepten klaarzetten' }).click()
  expect((await sent).postDataJSON()).toEqual({
    mode: 'draft',
    items: [
      {
        clip_id: 'bench',
        integration_id: 'yt',
        content: 'Bouw je eigen werkbank.\n\n#werkplaats #hout #tips #zelfmaken',
        title: 'Zo werkt een goede werkbank',
        settings: { type: 'private' },
      },
      {
        clip_id: 'bench',
        integration_id: 'tt',
        content: 'Voorstel voor tiktok.\n\n#werkplaats #hout #tips',
        settings: {
          privacy_level: 'SELF_ONLY',
          comment: false,
          duet: false,
          stitch: false,
          brand_organic_toggle: false,
          brand_content_toggle: false,
          content_posting_method: 'DIRECT_POST',
        },
      },
    ],
  })

  await expect(page.getByText('Alles is gelukt.')).toBeVisible()
  await expect(card(page, 'Werkplaats TV')).toContainText('Er is niets online geplaatst')

  await page.getByRole('button', { name: 'Bericht op @werkplaats verwijderen' }).click()
  const dialog = page.getByRole('dialog', { name: 'Bericht verwijderen?' })
  await dialog.getByRole('button', { name: 'Verwijderen' }).click()
  await expect(dialog).toContainText('Postiz is niet bereikbaar.')
  await dialog.getByRole('button', { name: 'Alleen uit TrendKnip halen' }).click()
  await expect(card(page, '@werkplaats')).toBeHidden()
  await expect(card(page, 'Werkplaats TV')).toBeVisible()
})

test('shows every problem next to its field before anything is sent', async ({ page }) => {
  await page.goto('/#/publish?clips=publish-todo,cc')
  await channel(page, 'Werkplaats TV').check()
  await channel(page, '@werkplaats').check()

  const hout = page.getByRole('article', { name: 'Welk hout kies je?' })
  await expect(hout.getByLabel('Bronvermelding')).toHaveValue('Bron: Open Atelier, CC BY')
  await expect(hout.getByLabel('Tekst', { exact: true })).toHaveValue('Voorstel voor youtube.')
  await hout.getByLabel('Bronvermelding').fill('')

  const lijm = page.getByRole('article', { name: 'Drie fouten met houtlijm' })
  await lijm.getByLabel('Titel').fill('')
  await lijm.getByLabel('Tekst', { exact: true }).fill('a'.repeat(2100))
  await expect(lijm).toContainText('Te lang voor @werkplaats: maximaal 2.000 tekens.')
  await lijm.getByLabel('Tekst', { exact: true }).fill('Kort.')

  let published = false
  page.on('request', (request) => {
    published ||= request.url().endsWith('/api/publish') && request.method() === 'POST'
  })
  await plan(page).getByRole('radio', { name: 'Inplannen' }).check()
  await page.getByRole('button', { name: '4 berichten inplannen' }).click()
  await expect(plan(page).getByLabel('Datum')).toBeFocused()
  await expect(plan(page)).toContainText('Kies een datum en een tijd.')

  await schedule(page, dateIn(-1), '12:00')
  await expect(plan(page)).toContainText('Dit moment is al voorbij')
  await schedule(page, dateIn(2), '12:00')

  await expect(plan(page)).toContainText('Nog 4 punten te regelen. Er is niets verstuurd.')
  await expect(page.getByText('Exporteer deze clip eerst.').first()).toBeVisible()
  await expect(lijm).toContainText('Werkplaats TV heeft een titel nodig.')
  await expect(hout).toContainText('Bronvermelding is verplicht bij Creative Commons.')
  await expect(page.getByLabel('Wat voeg je zelf toe?')).toHaveAttribute('aria-invalid', 'true')

  await page.getByRole('button', { name: 'Drie fouten met houtlijm exporteren' }).click()
  await lijm.getByLabel('Titel').fill('Drie fouten met houtlijm')
  await hout.getByLabel('Bronvermelding').fill('Bron: Open Atelier')
  await page.getByLabel('Wat voeg je zelf toe?').fill('Mijn commentaar bij elke stap.')
  await expect(plan(page).getByRole('alert')).toBeHidden()
  await expect(page.locator('[aria-invalid="true"]')).toHaveCount(0)
  expect(published).toBe(false)
})

test('posts now only after naming the channels, and keeps the others when one fails', async ({
  page,
}) => {
  await page.goto('/#/publish?clips=bench')
  await channel(page, 'Werkplaats TV').check()
  await channel(page, 'werkplaats.foto').check()
  await channel(page, 'Werkplaats BV').check()
  await page.getByLabel('Wie kan de video zien?').selectOption('Iedereen (openbaar)')
  await plan(page).getByRole('radio', { name: 'Nu plaatsen' }).check()

  const submit = plan(page).getByRole('button', { name: '3 berichten nu plaatsen' })
  await submit.click()
  const dialog = page.getByRole('dialog', { name: 'Nu online plaatsen?' })
  await expect(dialog).toContainText('Werkplaats TV · YouTube')
  await expect(dialog).toContainText('Iedereen (openbaar)')
  await expect(dialog).toContainText('werkplaats.foto · Instagram')
  // Enter without reading must not post anything.
  await expect(dialog.getByRole('button', { name: 'Terug' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(dialog).toBeHidden()

  await submit.click()
  await dialog.getByRole('button', { name: '3 berichten nu plaatsen' }).click()

  await expect(page.getByText('2 berichten zijn niet gelukt.')).toBeVisible()
  await expect(card(page, 'Werkplaats TV')).toContainText('Onderweg')

  const instagram = card(page, 'werkplaats.foto')
  await expect(instagram).toContainText('Postiz heeft dit bericht geweigerd')
  await expect(instagram).toContainText('Je krijgt geen dubbel bericht')
  await instagram.getByText('Melding van Postiz of het platform').click()
  await expect(instagram).toContainText('Media type is not allowed')
  await instagram.getByRole('button', { name: 'Opnieuw proberen' }).click()
  await expect(instagram.getByRole('status')).toHaveText('Onderweg')

  const linkedin = card(page, 'Werkplaats BV')
  await expect(linkedin.getByRole('status')).toHaveText('Onduidelijk')
  await expect(linkedin.getByRole('button', { name: 'Opnieuw proberen' })).toBeHidden()
  await linkedin.getByRole('button', { name: 'Het staat er niet, opnieuw versturen' }).click()
  const sure = page.getByRole('dialog', { name: 'Weet je zeker dat het er niet staat?' })
  await sure.getByRole('button', { name: 'Opnieuw versturen' }).click()
  await expect(linkedin.getByRole('status')).toHaveText('Onderweg')
  await expect(page.getByText('Alles is gelukt.')).toBeVisible()
})

test('schedules in local time and shows it in the calendar', async ({ page }) => {
  await page.goto('/#/publish?clips=bench')
  await channel(page, 'Werkplaats TV').check()
  await schedule(page, dateIn(3), '18:05')
  await expect(plan(page)).toContainText(/Online op .* om 18:05/)
  await expect(plan(page)).toContainText(ZONE)

  const sent = page.waitForRequest((request) => request.url().endsWith('/api/publish'))
  await page.getByRole('button', { name: 'Bericht inplannen' }).click()
  const { scheduled_at: moment } = (await sent).postDataJSON() as { scheduled_at: string }
  const local = new Date(moment).toLocaleString('sv-SE', { timeZone: ZONE })
  expect(local).toBe(`${dateIn(3)} 18:05:00`)

  await expect(card(page, 'Werkplaats TV')).toContainText('Gaat online op')
  await page.getByRole('button', { name: 'Bekijk in de kalender' }).click()

  const chosen = page.getByRole('gridcell', { selected: true })
  await expect(chosen).toContainText('18:05')
  await expect(chosen).toHaveAccessibleName(/, 1 bericht$/)

  await chosen.focus()
  await page.keyboard.press('ArrowLeft')
  await expect(chosen).toBeFocused()
  await expect(chosen).toHaveAccessibleName(/, 0 berichten$/)
  await expect(card(page, 'Werkplaats TV')).toBeHidden()
  await page.keyboard.press('ArrowRight')
  await expect(card(page, 'Werkplaats TV')).toBeVisible()

  await page.getByRole('button', { name: 'Week' }).click()
  await expect(page.getByRole('gridcell')).toHaveCount(7)
  await expect(chosen).toContainText('Zo werkt een goede werkbank')

  await page.getByRole('button', { name: 'Bericht op Werkplaats TV verwijderen' }).click()
  const dialog = page.getByRole('dialog', { name: 'Bericht verwijderen?' })
  await expect(dialog).toContainText('Het wordt niet geplaatst.')
  await dialog.getByRole('button', { name: 'Verwijderen' }).click()
  await expect(card(page, 'Werkplaats TV')).toBeHidden()
  await expect(chosen).toHaveAccessibleName(/, 0 berichten$/)
})

test('links to a published post, and works in the smallest window', async ({ page }) => {
  await page.setViewportSize({ width: 960, height: 640 })
  await page.goto('/#/publish?clips=bench')
  await channel(page, 'Werkplaats TV').check()
  await schedule(page, dateIn(2), '17:30')
  await expectNoSidewaysScrolling(page.getByRole('main'))
  await plan(page).getByRole('radio', { name: 'Nu plaatsen' }).check()
  await plan(page).getByRole('button', { name: 'Bericht nu plaatsen' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Bericht nu plaatsen' }).click()
  await expect(card(page, 'Werkplaats TV')).toContainText('Onderweg')

  await page.getByRole('link', { name: 'Kalender' }).click()
  await expect(card(page, 'Werkplaats TV').getByRole('status')).toHaveText('Geplaatst')
  await expectNoSidewaysScrolling(page.getByRole('main'))

  await page.context().route('https://www.youtube.com/**', (route) => route.fulfill({ body: 'ok' }))
  const opened = page.waitForEvent('popup')
  await page.getByRole('button', { name: 'Bericht openen' }).click()
  await expect(await opened).toHaveURL('https://www.youtube.com/shorts/x')
})

test('keeps unfinished work when visiting another screen', async ({ page }) => {
  await page.goto('/#/publish?clips=bench')
  await channel(page, 'Werkplaats BV').check()
  await page.getByLabel('Tekst', { exact: true }).fill('Nog niet klaar.')
  await page.getByRole('link', { name: 'Kalender' }).click()
  await page.getByRole('link', { name: 'Projecten' }).click()
  await page.getByRole('link', { name: 'Publiceren' }).click()
  await expect(page.getByLabel('Tekst', { exact: true })).toHaveValue('Nog niet klaar.')
})
