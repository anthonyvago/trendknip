import { readFileSync } from 'node:fs'

import { expect, test, type Page } from '@playwright/test'

import { callApi, projectSources, saveSettings, startJob } from './backend'
import { chooseFile, filePath, openProject, stayOnClip } from './helpers'

/** A real import and analysis, on a computer that may be busy. */
const ANALYSIS_MS = 40_000

const chooseOwn = (page: Page) => page.getByLabel('Het is mijn eigen video').check()

const row = (page: Page, title: string) =>
  page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: title }) })

test('takes a video from file to clips', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Van begin tot eind.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()

  const dialog = page.getByRole('dialog', { name: 'Van begin tot eind' })
  chooseFile(page, 'gesprek.srt')
  await dialog.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(dialog.getByText('Transcriberen is niet nodig')).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Highlights zoeken' })).toBeDisabled()
  await expect(dialog.getByLabel('De video is Creative Commons')).toHaveCount(0)
  await chooseOwn(page)
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()

  await expect(page.getByRole('progressbar')).toBeVisible()
  await expect(page.locator('[aria-current="step"]')).toBeVisible()
  // The editor opens by itself when the analysis is done.
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })

  await page.goto('/#/projects')
  await expect(row(page, 'Van begin tot eind')).toContainText(/\d clips?/)
})

test('says what is wrong with a file and keeps working', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'gesprek.srt')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(page.getByRole('alert')).toContainText('Kies een video')
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toBeEnabled()
})

test('accepts a dropped file', async ({ page }) => {
  await page.goto('/#/projects')
  await expect(page.getByRole('list')).toBeVisible()
  const transfer = await page.evaluateHandle((video) => {
    const bytes = Uint8Array.from(atob(video), (letter) => letter.charCodeAt(0))
    const data = new DataTransfer()
    data.items.add(new File([bytes], 'Gesleept.mp4', { type: 'video/mp4' }))
    return data
  }, readFileSync(filePath('video.mp4')).toString('base64'))
  const heading = page.getByRole('heading', { level: 1 })
  await heading.dispatchEvent('dragover', { dataTransfer: transfer })
  await expect(page.getByText('Laat los om toe te voegen')).toBeVisible()
  await heading.dispatchEvent('drop', { dataTransfer: transfer })
  await expect(page.getByRole('dialog', { name: 'Gesleept' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(row(page, 'Gesleept')).toContainText('Klaar om highlights te zoeken')
})

test('copies several videos in one list, also on other screens, and asks once for the right', async ({
  page,
}) => {
  // The second file goes slowly, so there is time to look.
  let release = () => {}
  const held = new Promise<void>((resolve) => (release = resolve))
  await page.route('**/api/sources/import', async (route) => {
    if (route.request().postDataJSON().path.includes('Reeks 2')) await held
    await route.continue()
  })
  await page.goto('/#/projects')
  page.once('dialog', (dialog) => void dialog.accept(['Reeks 1.mp4', 'Reeks 2.mp4'].map(filePath).join('|')))
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  const status = page.getByRole('status').filter({ hasText: 'toevoegen:' })
  await expect(status).toContainText('2 van 2 toevoegen: Reeks 2.mp4')
  await expect(row(page, 'Reeks 1')).toBeVisible()

  // Another one joins, and leaving the screen changes nothing.
  chooseFile(page, 'Reeks 3.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(status).toContainText('2 van 3 toevoegen')
  await page.getByRole('link', { name: 'Publiceren', exact: true }).click()
  await page.getByRole('link', { name: 'Projecten', exact: true }).click()
  await expect(status).toContainText('2 van 3 toevoegen')
  release()

  const dialog = page.getByRole('dialog', { name: 'Waarom mag je deze 3 video’s gebruiken?' })
  await expect(dialog).toBeVisible({ timeout: 15_000 })
  const go = dialog.getByRole('button', { name: 'Highlights zoeken in 3 video’s' })
  await expect(go).toBeDisabled()
  await chooseOwn(page)
  await go.click()
  await expect(dialog).toBeHidden()
  await expect(page).toHaveURL(/projects$/)
  for (const name of ['Reeks 1', 'Reeks 2', 'Reeks 3']) {
    await expect(row(page, name)).toContainText(/\d clips?/, { timeout: ANALYSIS_MS })
  }

  // The same file again is a question, not a second project.
  chooseFile(page, 'Reeks 1.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  const known = page.getByRole('status').filter({ hasText: 'staat al bij je projecten' })
  await expect(known).toBeVisible()
  await expect(row(page, 'Reeks 1')).toHaveCount(1)
  await known.getByRole('link', { name: 'Project openen' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible()
})

test('skips one file or stops the whole list, and leaves nothing behind', async ({ page, request }) => {
  const before = (await projectSources(request)).length
  const held: (() => void)[] = []
  const stopped: string[] = []
  await page.route('**/api/sources/import', async (route) => {
    await new Promise<void>((resolve) => held.push(resolve))
    await route.fulfill({ status: 409, json: { detail: { code: 'cancelled', message: '' } } })
  })
  await page.route('**/api/sources/importing/*', (route) => {
    if (route.request().method() === 'DELETE') {
      stopped.push(route.request().url())
      held.shift()?.()
    }
    return route.fulfill({ json: { progress: 0.4 } })
  })
  await page.goto('/#/projects')
  page.once('dialog', (dialog) => void dialog.accept('/a/een.mp4|/a/twee.mp4|/a/drie.mp4'))
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  const status = page.getByRole('status').filter({ hasText: 'toevoegen:' })
  await expect(status).toContainText('1 van 3 toevoegen: een.mp4')
  await status.getByRole('button', { name: 'Deze overslaan' }).click()
  await expect(status).toContainText('2 van 3 toevoegen: twee.mp4')
  await status.getByRole('button', { name: 'Alles annuleren' }).click()
  await expect(status).toHaveCount(0)
  expect(stopped).toHaveLength(2)
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(await projectSources(request)).toHaveLength(before)
})

test('asks for the right per video, and skips one', async ({ page }) => {
  await page.goto('/#/projects')
  page.once('dialog', (dialog) => void dialog.accept(['Apart 1.mp4', 'Apart 2.mp4'].map(filePath).join('|')))
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('radio', { name: 'Per video' }).check()
  await expect(dialog.getByText('Video 1 van 2: Apart 1')).toBeVisible()
  await dialog.getByRole('button', { name: 'Deze video overslaan' }).click()
  await expect(dialog.getByText('Video 2 van 2: Apart 2')).toBeVisible()
  await expect(dialog.getByLabel('Het is mijn eigen video')).not.toBeChecked()
  await dialog.getByLabel('Ik heb toestemming').check()
  await dialog.getByLabel('Waar blijkt de toestemming uit?').fill('Mail van 6 mei')
  await dialog.getByRole('button', { name: 'Highlights zoeken in 1 video' }).click()
  await expect(row(page, 'Apart 2')).toContainText(/\d clips?/, { timeout: ANALYSIS_MS })
  await expect(row(page, 'Apart 1')).toContainText('Klaar om highlights te zoeken')
})

test('accepts a dropped file on another screen', async ({ page }) => {
  await page.goto('/#/publish')
  const transfer = await page.evaluateHandle((video) => {
    const bytes = Uint8Array.from(atob(video), (letter) => letter.charCodeAt(0))
    const data = new DataTransfer()
    data.items.add(new File([bytes], 'Van elders.mp4', { type: 'video/mp4' }))
    return data
  }, readFileSync(filePath('video.mp4')).toString('base64'))
  const main = page.getByRole('main')
  await main.dispatchEvent('dragover', { dataTransfer: transfer })
  await expect(page.getByText('Laat los om toe te voegen')).toBeVisible()
  await main.dispatchEvent('drop', { dataTransfer: transfer })
  await expect(page.getByRole('dialog', { name: 'Van elders' })).toBeVisible()
  await expect(page).toHaveURL(/projects$/)
})

test('explains a failure and continues where it stopped', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'no-speech.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await chooseOwn(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()

  await expect(page.getByRole('alert')).toBeVisible({ timeout: ANALYSIS_MS })
  const project = page.url()
  const asked = page.waitForEvent('dialog')
  await page.getByRole('link', { name: 'Andere video kiezen' }).click({ noWaitAfter: true })
  await (await asked).dismiss()
  await expect(page).toHaveURL(/projects$/)
  await page.goto(project)
  await page.getByRole('button', { name: 'Opnieuw proberen', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
})

test('points to the settings when the AI key is wrong', async ({ page }) => {
  await openProject(page, 'Lezing over luisteren')
  await expect(page.getByRole('link', { name: 'Naar instellingen' })).toHaveAttribute(
    'href',
    '#/settings/ai',
  )
  await page.getByRole('link', { name: 'Naar instellingen' }).click()
  await page.getByRole('link', { name: 'Terug naar het project' }).click()
  await expect(page.getByRole('button', { name: 'Verder zonder AI' })).toBeVisible()
})

test('cancels and resumes an analysis', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Lang verhaal.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await chooseOwn(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()
  await page.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByText('Je hebt het zoeken geannuleerd')).toBeVisible({
    timeout: ANALYSIS_MS,
  })
  // The button that had the focus is gone, but the keyboard stays where the work is.
  await expect(page.getByRole('button', { name: 'Verdergaan' })).toBeFocused()
  await page.getByRole('button', { name: 'Verdergaan' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
})

test('deletes only after telling what disappears', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Weg ermee.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toBeFocused()

  const remove = page.getByRole('button', { name: 'Weg ermee verwijderen' })
  await remove.click()
  await expect(page.getByRole('dialog')).toContainText('geëxporteerd, blijven staan')
  await page.getByRole('button', { name: 'Bewaren' }).click()
  await expect(row(page, 'Weg ermee')).toBeVisible()
  await expect(remove).toBeFocused()

  await remove.click()
  await page.getByRole('button', { name: 'Video verwijderen' }).click()
  await expect(row(page, 'Weg ermee')).toHaveCount(0)
  // The button that opened the dialog is gone too.
  await expect(page.getByRole('main')).toBeFocused()
})

test('says what to do when there is nothing yet', async ({ page }) => {
  await page.route('**/api/sources', (route) => route.fulfill({ json: [] }))
  await page.goto('/#/projects')
  await expect(page.getByRole('heading', { name: 'Begin met een video' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Video toevoegen' })).toHaveCount(1)
})

test('asks before the text of a video goes to another computer', async ({ page, request }) => {
  const { providers } = await callApi<{ providers: object }>(request, 'GET', '/settings')
  await saveSettings(request, {
    active_provider: 'ollama',
    providers: { ollama: { model: 'm', base_url: 'https://ollama.invalid' } },
    general: { ai_notice_accepted: [] },
  })
  try {
    await page.goto('/#/projects')
    chooseFile(page, 'Naar de AI.mp4')
    await page.getByRole('button', { name: 'Video toevoegen' }).click()
    const start = page
      .getByRole('dialog', { name: 'Naar de AI' })
      .getByRole('button', { name: 'Highlights zoeken' })
    await chooseOwn(page)
    await start.click()

    const notice = page.getByRole('dialog', { name: 'De tekst van je video gaat naar buiten' })
    await notice.getByRole('button', { name: 'Annuleren' }).click()
    await expect(start).toBeFocused()
    await expect(page.getByRole('progressbar')).toHaveCount(0)

    await start.click()
    await notice.getByRole('button', { name: 'Begrepen' }).click()
    await expect(notice).toBeHidden()
    await expect(page.getByRole('progressbar').first()).toBeVisible()
  } finally {
    await saveSettings(request, { active_provider: 'quick', providers })
  }
})

test('asks for the rights of a project that has none, also through the API', async ({
  page,
  request,
}) => {
  const title = 'Lezing over luisteren'
  const source = (await projectSources(request)).find((item) => item.title === title)!
  const refused = await startJob(request, source.id)
  expect(refused.status()).toBe(409)
  expect(await refused.json()).toMatchObject({ detail: { code: 'rights_required' } })

  await openProject(page, title)
  await page.getByRole('button', { name: 'Opnieuw proberen' }).click()
  const dialog = page.getByRole('dialog')
  await chooseOwn(page)
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
})

test('keeps clips without their video, and works again with the file', async ({ page }) => {
  await stayOnClip(page)
  await page.goto('/#/projects')
  await expect(row(page, 'Gesprek met de boswachter')).toContainText('Video verwijderd om ruimte te besparen')
  await openProject(page, 'Gesprek met de boswachter')
  const missing = page.getByRole('region', { name: 'Het videobestand is opgeruimd' })
  await expect(missing).toBeVisible()
  await expect(page.getByRole('region', { name: 'Bronvermelding' })).toContainText(
    'Boswachter Noor',
  )
  await expect(page.getByRole('region', { name: 'Transcript' })).toContainText('vijftig')
  await expect(page.getByRole('alert')).toHaveCount(0)
  await page.getByRole('button', { name: 'Goedkeuren' }).click()
  await expect(page.getByRole('button', { name: 'Clip exporteren' })).toBeDisabled()

  chooseFile(page, 'Te kort.mp4')
  await missing.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(missing.getByRole('alert')).toContainText('andere lengte')

  chooseFile(page, 'Eerste gesprek.mp4')
  await missing.getByRole('button', { name: 'Bestand kiezen' }).click()
  await expect(page.getByRole('region', { name: 'Voorbeeld van de clip' })).toBeVisible()
  const exportButton = page.getByRole('button', { name: 'Clip exporteren' })
  await expect(exportButton).toBeEnabled()
  // What was changed without the video is saved like anything else.
  await expect(page.getByText('Opgeslagen', { exact: true })).toBeVisible()
  await page.reload()
  await expect(exportButton).toBeEnabled()
})

test('several projects each say what they do or wait for', async ({ page, request }) => {
  await callApi(request, 'POST', '/test/projects', { count: 5 })
  const later = new Date(Date.now() + 5 * 60_000)
  const states: Record<string, object> = {
    'Archief 1': { status: 'running', current_stage: 'transcribe', progress: 0.4 },
    'Archief 2': { status: 'running', current_stage: 'download', progress: 0.1 },
    'Archief 3': { status: 'queued', current_stage: 'transcribe', progress: 0.25 },
    'Archief 4': {
      ...{ status: 'queued', current_stage: 'download', progress: 0 },
      paused_until: later.toISOString(),
    },
    'Archief 0': { status: 'queued', current_stage: '', progress: 0 },
  }
  await page.route('**/api/jobs', async (route) => {
    const response = await route.fetch()
    const jobs = (await response.json()) as { id: string; source: { title: string } }[]
    const busy = jobs.find(({ source }) => source.title === 'Archief 1')!.id
    states['Archief 3'] = { place: 2, waits_for: busy, ...states['Archief 3'] }
    await route.fulfill({
      response,
      json: jobs.map((job) => ({ ...job, ...states[job.source.title] })),
    })
  })
  let asked = 0
  await page.route('**/api/jobs/*/first', (route) => {
    asked += 1
    states['Archief 3'] = { ...states['Archief 3'], is_first: true }
    return route.fulfill({ json: {} })
  })
  const project = (title: string) =>
    page.getByRole('listitem').filter({ has: page.getByRole('link', { name: title, exact: true }) })
  try {
    await page.goto('/#/projects')
    await expect(project('Archief 1')).toContainText('Spraak omzetten in tekst')
    await expect(project('Archief 2')).toContainText('Downloaden')
    await expect(project('Archief 3')).toContainText('Wacht op de spraakherkenning')
    const time = later.toLocaleTimeString('nl', { timeStyle: 'short' })
    await expect(project('Archief 4')).toContainText('Deze website weigerde net een video')
    await expect(project('Archief 4')).toContainText(time)
    await expect(project('Archief 0')).toContainText('Wacht op zijn beurt')
    await expect(project('Archief 3')).toContainText(/Nummer 2 in de rij. Nu bezig met: Archief 1 \(\d+\s?%\)/)
    const menu = page.getByRole('navigation', { name: 'Hoofdmenu' })
    await expect(menu.getByRole('link', { name: /^Bezig met \d video’s, \d+\s?%$/ })).toBeVisible()
    // One bar for each that has begun.
    await expect(page.getByRole('progressbar')).toHaveCount(3)
    await expect(page.getByRole('progressbar', { name: 'Wacht op de spraakherkenning' })).toHaveCount(1)

    // Only what waits can go first.
    await expect(page.getByRole('button', { name: /eerst doen$/ })).toHaveCount(3)
    const first = page.getByRole('button', { name: 'Archief 3 eerst doen' })
    await first.focus()
    await page.keyboard.press('Enter')
    const done = page.getByRole('button', { name: 'Archief 3 is als eerste aan de beurt' })
    await expect(done).toBeFocused()
    await page.keyboard.press('Enter')
    expect(asked).toBe(1)
  } finally {
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await callApi(request, 'DELETE', '/test/projects')
  }
})

test('opens the clips while their faces are still being looked for', async ({ page }) => {
  let release = () => {}
  const held = new Promise<void>((resolve) => (release = resolve))
  await page.route('**/api/clips/*/crop-path', async (route) => {
    await held
    await route.continue()
  })
  await page.route('**/api/jobs', async (route) => {
    const response = await route.fetch()
    const jobs = (await response.json()) as { source: { title: string } }[]
    const framing = (title: string) =>
      title === 'Podcast aflevering 12' ? { done: 1, total: 4 } : null
    await route.fulfill({
      response,
      json: jobs.map((job) => ({ ...job, framing: framing(job.source.title) })),
    })
  })
  await page.goto('/#/projects')
  await expect(row(page, 'Podcast aflevering 12')).toContainText('Bij nog 3 clips')
  await expect(page.getByRole('navigation')).toContainText('Gezichten volgen: nog 3 clips')
  await openProject(page, 'Podcast aflevering 12')
  const busy = page.getByText('De app zoekt de gezichten in deze clip')
  await expect(busy).toBeVisible()
  if (process.env.TK_SHOTS) await page.screenshot({ path: `${process.env.TK_SHOTS}/framing.png` })
  // Nothing has to wait for it.
  await expect(page.getByRole('button', { name: 'Goedkeuren' })).toBeEnabled()
  await page.getByRole('button', { name: 'Afspelen' }).click()
  await expect(page.getByRole('button', { name: 'Pauzeren' })).toBeVisible()
  release()
  await expect(busy).toHaveCount(0)
})

test('a file goes before a download that waits after a refusal', async ({ page, request }) => {
  await callApi(request, 'POST', '/test/projects', { count: 1 })
  const all = await callApi<{ id: string; source: object & { id: string; title: string } }[]>(
    request,
    'GET',
    '/jobs',
  )
  const job = all.find(({ source }) => source.title === 'Archief 0')!
  const later = new Date(Date.now() + 5 * 60_000)
  let state: object = { status: 'queued', current_stage: 'download', progress: 0, clip_count: 0 }
  const answer = () => ({
    ...{ ...job, paused_until: later.toISOString(), is_first: false, ...state },
    source: { ...job.source, video_id: 'abcdefghijk', type: 'youtube', file_state: 'pending' },
  })
  const calls: string[] = []
  await page.route(`**/api/jobs/${job.id}`, (route) => route.fulfill({ json: answer() }))
  await page.route(`**/api/jobs/${job.id}/events`, (route) => route.abort())
  await page.route(`**/api/jobs/${job.id}/cancel`, (route) => {
    calls.push('cancel')
    state = { ...state, status: 'cancelled' }
    return route.fulfill({ json: answer() })
  })
  await page.route(`**/api/sources/${job.source.id}/file`, (route) => {
    calls.push('file')
    return route.fulfill({ json: job.source })
  })
  await page.route(`**/api/jobs/${job.id}/retry`, (route) => {
    calls.push('retry')
    return route.fulfill({ json: answer() })
  })
  try {
    await page.goto(`/#/projects/${job.id}`)
    const time = later.toLocaleTimeString('nl', { timeStyle: 'short' })
    await expect(page.getByText('YouTube weigerde net een video')).toContainText(time)
    chooseFile(page, 'Eerste gesprek.mp4')
    await page.getByRole('button', { name: 'Bestand kiezen' }).click()
    await expect.poll(() => calls).toEqual(['cancel', 'file', 'retry'])
  } finally {
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await callApi(request, 'DELETE', '/test/projects')
  }
})

test('shows every project, and comes back to the same place', async ({ page, request }) => {
  await callApi(request, 'POST', '/test/projects', { count: 500 })
  try {
    await page.goto('/#/projects')
    await expect(page.getByText(/^5\d\d projecten$/)).toBeVisible()
    const middle = page.getByRole('link', { name: 'Archief 250', exact: true })
    await middle.scrollIntoViewIfNeeded()
    const place = () => page.locator('main').evaluate((screen) => screen.scrollTop)
    const before = await place()
    await middle.click()
    await expect(page.getByRole('region', { name: 'Het videobestand is opgeruimd' })).toBeVisible()
    await page.getByRole('link', { name: '← Projecten' }).click()
    await expect(middle).toBeInViewport()
    expect(Math.abs((await place()) - before)).toBeLessThan(50)

    // Publish uses the same list, so an old clip can still be posted.
    const clips = await callApi<{ approved_count: number }[]>(request, 'GET', '/jobs')
    expect(clips.filter(({ approved_count }) => approved_count).length).toBeGreaterThanOrEqual(500)
  } finally {
    await callApi(request, 'DELETE', '/test/projects')
  }
})

test('finds projects by name and by what they need', async ({ page, request }) => {
  await callApi(request, 'POST', '/test/projects', { count: 8 })
  try {
    await page.goto('/#/projects')
    await page.getByRole('searchbox', { name: 'Zoek een project' }).fill('archief 3')
    const list = page.getByRole('list', { name: 'Projecten' }).getByRole('listitem')
    await expect(list).toHaveCount(1)
    await expect(list).toContainText('1 clip · 1 goedgekeurd')
    await page.getByRole('button', { name: /^Vraagt aandacht/ }).click()
    await expect(page.getByText('Geen projecten gevonden.')).toBeVisible()
    await page.getByRole('button', { name: 'Alles tonen' }).click()
    await page.getByRole('button', { name: /^Vraagt aandacht/ }).click()
    await expect(row(page, 'Archief 3')).toHaveCount(0)
    await page.getByRole('button', { name: /^Klaar/ }).click()
    await expect(row(page, 'Archief 3')).toBeVisible()
    await page.getByRole('button', { name: /^Alle / }).click()
  } finally {
    await callApi(request, 'DELETE', '/test/projects')
  }
})

test('tries projects again from the list, one or all that stopped together', async ({
  page,
  request,
}) => {
  await callApi(request, 'POST', '/test/projects', { count: 3 })
  let failed = true
  await page.route('**/api/jobs', async (route) => {
    const response = await route.fetch()
    const jobs: { source: { title: string } }[] = await response.json()
    const changed = jobs.map((job) =>
      failed && job.source.title.startsWith('Archief')
        ? { ...job, status: 'failed', error_code: 'ai_bad_answer' }
        : job,
    )
    await route.fulfill({ response, json: changed })
  })
  const calls: string[] = []
  await page.route('**/api/jobs/*/retry', (route) => {
    calls.push(route.request().url())
    failed = calls.length < 4
    return route.fulfill({ json: {} })
  })
  try {
    await page.goto('/#/projects')
    await expect(row(page, 'Archief 1').getByRole('link', { name: /^Wat kan ik doen/ })).toBeVisible()
    await page.getByRole('button', { name: 'Archief 1 opnieuw proberen' }).click()
    await expect.poll(() => calls.length).toBe(1)
    const together = page.getByRole('region', { name: '3 projecten zijn om dezelfde reden gestopt.' })
    await together.getByRole('button', { name: 'Allemaal opnieuw proberen' }).click()
    await expect.poll(() => new Set(calls).size).toBe(3)
    expect(calls).toHaveLength(4)
    await expect(together).toBeHidden()
  } finally {
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await callApi(request, 'DELETE', '/test/projects')
  }
})

test('names the posts that stay in Postiz when a project is deleted', async ({ page, request }) => {
  const key = '/settings/secrets/postiz_api_key'
  await callApi(request, 'POST', '/test/publish')
  await callApi(request, 'PUT', key, { value: 'test-key-0123456789' })
  try {
    const item = { clip_id: 'publish-bench', integration_id: 'ch-youtube', title: 'Bank', content: 'Bank' }
    await callApi(request, 'POST', '/publish', {
      mode: 'schedule',
      scheduled_at: '2027-03-05T16:00:00Z',
      items: [{ ...item, settings: { type: 'private' } }],
    })
    await expect
      .poll(async () => (await callApi<{ status: string }[]>(request, 'GET', '/publish/calendar'))[0]?.status)
      .toBe('scheduled')

    await page.goto('/#/projects')
    await page.getByRole('button', { name: 'Werkbank bouwen, deel 1 verwijderen' }).click()
    const posts = page.getByRole('region', { name: '1 bericht staat nog klaar in Postiz' })
    await expect(posts).toContainText('5 maart 2027')
    await expect(posts).toContainText('Zo werkt een goede werkbank')
    await posts.getByRole('link', { name: 'Kalender openen' }).click()
    await expect(page).toHaveURL(/view=calendar&day=2027-03-05/)
  } finally {
    await callApi(request, 'DELETE', '/test/publish')
    await callApi(request, 'DELETE', key)
  }
})

test('finds highlights again next to the clips that are there', async ({ page }) => {
  const title = 'Podcast aflevering 12'
  await page.goto('/#/projects')
  await page.getByRole('button', { name: `Opnieuw highlights zoeken in ${title}` }).click()
  const dialog = page.getByRole('dialog', { name: 'Opnieuw highlights zoeken' })
  await expect(dialog).toContainText('naast de huidige')
  await chooseOwn(page)
  await dialog.getByRole('button', { name: 'Highlights zoeken', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({
    timeout: ANALYSIS_MS,
  })
  const analyses = page.getByRole('region', { name: 'Analyses van deze video' })
  await expect(analyses.getByRole('link')).toHaveCount(2)
  await expect(analyses.getByRole('button', { name: 'Opnieuw highlights zoeken' })).toBeVisible()

  await analyses.getByRole('link').nth(1).click()
  await expect(page.getByRole('heading', { name: '3 clips' })).toBeVisible()
  await page.goto('/#/projects')
  await expect(row(page, title)).toContainText('2 analyses')
})

test('says elsewhere in the app that an analysis has finished', async ({ page }) => {
  await page.goto('/#/projects')
  chooseFile(page, 'Even weg.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  await chooseOwn(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Highlights zoeken' }).click()
  await expect(page.getByRole('progressbar')).toBeVisible()

  const menu = page.getByRole('navigation', { name: 'Hoofdmenu' })
  await menu.getByRole('link', { name: 'Instellingen' }).click()
  await expect(menu.getByRole('status')).toContainText('De highlights van Even weg zijn klaar', {
    timeout: ANALYSIS_MS,
  })
  await expect(menu.getByRole('link', { name: 'Projecten' })).toContainText('1 ding klaar')
  await menu.getByRole('link', { name: 'Bekijken' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible()
  await expect(menu.getByRole('status')).toBeEmpty()
  await expect(menu.getByRole('link', { name: 'Projecten' })).not.toContainText('klaar')
})

test('shows no broken picture when a still is missing', async ({ page }) => {
  await page.route('**/media/thumbnail/**', (route) => route.fulfill({ status: 404 }))
  await page.goto('/#/projects')
  await expect(row(page, 'Podcast aflevering 12')).toBeVisible()
  await expect(page.locator('main img')).toHaveCount(0)
})

test('fetches a picture once, however often the list asks again', async ({ page }) => {
  const pictures: string[] = []
  page.on('request', (sent) => {
    if (sent.url().includes('/media/thumbnail/')) pictures.push(sent.url())
  })
  await page.goto('/#/projects')
  await expect(page.getByRole('list').first()).toBeVisible()
  for (let time = 0; time < 3; time++) {
    // As while an analysis runs: another second, so another moment in the answer.
    await page.waitForTimeout(1100)
    await page.getByRole('link', { name: 'Ontdekken' }).click()
    await page.getByRole('link', { name: 'Projecten' }).click()
  }
  expect(pictures.length).toBeGreaterThan(0)
  expect(new Set(pictures).size).toBe(new Set(pictures.map((url) => url.split('?')[0])).size)
})
