import { expect, test, type Page } from '@playwright/test'

import { filePath } from './helpers'
import {
  character,
  doneVideo,
  fakeCreate,
  look,
  makeCreation,
  makeStory,
  makeVideo,
  type FakeCreate,
} from './fakeCreate'

/* The screen itself, with imitated answers. See fakeCreate.ts. */
test.use({ locale: 'nl-NL' })

let fake: FakeCreate
test.beforeEach(async ({ page }) => {
  fake = await fakeCreate(page)
})

const field = (page: Page) => page.getByRole('textbox', { name: 'Wat voor video wil je?' })
const understood = (page: Page) => page.getByRole('group', { name: 'Zo begrijpt de app je opdracht' })
const sent = (call: string) => fake.calls.filter((item) => item.call === call).map(({ body }) => body)

test('one sentence and one click make one video, which fills while it is made', async ({ page }) => {
  await page.goto('/#/create')
  await expect(field(page)).toBeFocused()
  const make = page.getByRole('button', { name: 'Video maken', exact: true })
  await expect(make).toBeDisabled()
  await page.keyboard.type('Een Roblox-video, ongeveer 20 seconden, verzin zelf iets')
  await expect(understood(page)).toContainText('Zelf bedacht verhaal over: Roblox')
  await expect(understood(page).getByLabel('Lengte')).toHaveValue('20')
  await expect(understood(page)).toContainText('Stem: Sanne (aanbevolen)')
  await expect(page.getByText(/^De stem komt er nog aan \(34%\)/)).toBeVisible()
  await expect(page.getByRole('link', { name: /^Stemmen downloaden, \d+\s?%$/ })).toBeVisible()
  await page.keyboard.press('Control+Enter')

  // The plan has nothing that the user did not say. The voice is the one on the screen.
  await expect.poll(() => sent('POST /create')).toMatchObject([
    {
      prompt: 'Een Roblox-video, ongeveer 20 seconden, verzin zelf iets',
      plan: {},
      options: { voice: { kind: 'computer', id: '' } },
      confirm_download: false,
    },
  ])
  await expect(field(page)).toHaveValue('')
  const video = page.getByRole('article')
  await expect(video).toBeInViewport()
  await expect(video).toContainText('Wacht op zijn beurt')

  fake.creations[0]!.videos = [
    makeVideo(0, { status: 'working', step: 'voice', step_done: 1, step_of: 3, story: makeStory(0) }),
  ]
  await expect(page.getByRole('heading', { name: 'De toren zonder uitgang' })).toBeVisible()
  await expect(video).toContainText('Het verhaal wordt voorgelezen (2 van 3)')

  // The work goes on elsewhere in the app, and leads back.
  await page.getByRole('link', { name: 'Publiceren', exact: true }).click()
  await page.getByRole('link', { name: /^1 video maken, \d+\s?%$/ }).click()

  fake.creations[0] = { ...fake.creations[0]!, status: 'done', job_id: 'job-1', videos: [doneVideo(0)] }
  await expect(video.getByRole('link', { name: /openen in de editor$/ })).toHaveAttribute(
    'href',
    '#/projects/job-1?clip=clip-1',
  )
  await expect(video.getByRole('button', { name: 'Exporteren' })).toBeVisible()
  await video.getByRole('button', { name: /afspelen$/ }).click()
  await expect(video.getByRole('button', { name: /pauzeren$/ })).toBeVisible()
  // It stops at the end of its own part of the file.
  await expect(video.getByRole('button', { name: /afspelen$/ })).toBeVisible({ timeout: 10_000 })
})

test('every part of what the app understood can be changed in place', async ({ page }) => {
  await page.goto('/#/create')
  await field(page).fill('iets over een vuurtoren')
  const line = understood(page)
  await line.getByLabel('Aantal').selectOption('3')
  await expect(page.getByRole('button', { name: '3 video’s maken' })).toBeVisible()
  await line.getByLabel('Taal').selectOption('en')
  await line.getByRole('button', { name: 'Stem die bij de video past' }).click()
  const voices = page.getByRole('dialog', { name: 'Kies een stem' })
  await expect(voices.getByRole('button', { name: 'Luisteren naar Danny' })).toBeEnabled()
  await voices.getByRole('searchbox').fill('vrouw brits')
  await expect(voices.getByRole('radio')).toHaveCount(1)
  await voices.getByRole('radio', { name: /^Poppy/ }).check()
  await voices.getByRole('button', { name: 'Klaar' }).click()
  await line.getByRole('button', { name: /^Beeld kiezen/ }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('checkbox', { name: /^Getekend/ })).toBeDisabled()
  await expect(dialog.getByRole('checkbox', { name: /^Pexels/ })).toBeDisabled()
  await dialog.getByRole('checkbox', { name: /^Je eigen opnames/ }).check()
  await dialog.getByRole('button', { name: 'Klaar' }).click()
  await page.getByRole('button', { name: '3 video’s maken' }).click()
  await expect.poll(() => sent('POST /create')).toMatchObject([
    {
      plan: { count: 3, language: 'en' },
      options: { voice: { id: 'pokka:en/en-gb-f' }, pictures: ['own', 'drawn'] },
    },
  ])
})

test('without an AI it says what helps, and makes the story of the user', async ({ page }) => {
  fake.choices.writer = { ...fake.choices.writer, provider: 'quick', ready: false, error_code: 'writer_missing' }
  await page.goto('/#/create')
  await field(page).fill('een video over de zee')
  await expect(page.getByRole('button', { name: 'Video maken', exact: true })).toBeDisabled()
  await expect(page.getByRole('link', { name: 'Ollama instellen' })).toHaveAttribute('href', '#/settings/ai')
  await page.getByRole('button', { name: 'Zelf het verhaal schrijven of plakken' }).click()
  await page.getByRole('textbox', { name: 'Verhaal 1' }).fill('Er klopte iemand op de vuurtoren.')
  await page.getByRole('button', { name: 'Nog een verhaal' }).click()
  await page.getByRole('textbox', { name: 'Verhaal 2' }).fill('Het licht ging uit.')
  await page.getByRole('button', { name: '2 video’s maken' }).click()
  await expect.poll(() => sent('POST /create')).toMatchObject([
    { stories: ['Er klopte iemand op de vuurtoren.', 'Het licht ging uit.'] },
  ])
})

test('one of five that fails does not stop the others, and each can be changed', async ({ page }) => {
  fake.creations = [
    makeCreation({
      prompt: '5 video’s over Roblox',
      job_id: 'job-1',
      videos: [
        doneVideo(0),
        makeVideo(1, { status: 'failed', step: 'story', error_code: 'story_too_alike', story: makeStory(1) }),
        makeVideo(2, { status: 'working', step: 'story' }),
        makeVideo(3),
        makeVideo(4),
      ],
    }),
  ]
  await page.goto('/#/create')
  const cards = page.getByRole('list', { name: 'Video’s' }).getByRole('listitem')
  await expect(cards).toHaveCount(5)
  await expect(cards.nth(1).getByRole('alert')).toContainText('te veel lijken op een van de andere')
  await cards.nth(1).getByRole('button', { name: /opnieuw maken$/ }).click()
  await cards.nth(2).getByRole('button', { name: 'Video 3 annuleren' }).click()
  await expect.poll(() => fake.calls.map(({ call }) => call)).toEqual([
    'POST /create/creation-1/videos/video-2/make',
    'POST /create/creation-1/videos/video-3/cancel',
  ])

  // Only what changed goes along, and then that video is made again.
  fake.calls.length = 0
  await cards.nth(0).getByRole('button', { name: /wijzigen$/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Het verhaal wijzigen' })
  await dialog.getByRole('textbox', { name: 'Zin 2', exact: true }).fill('Beneden was alles wit.')
  await dialog.getByRole('button', { name: 'Bewaren en bijwerken' }).click()
  await expect(dialog).toBeHidden()
  expect(fake.calls.map(({ call }) => call)).toEqual([
    'PATCH /create/creation-1/videos/video-1',
    'POST /create/creation-1/videos/video-1/make',
  ])
  expect(fake.calls[0]!.body).toMatchObject({ scenes: [{ id: 'scene-0-0' }, { text: 'Beneden was alles wit.' }, {}] })
  expect(fake.calls[0]!.body).not.toHaveProperty('title')

  await page.getByRole('button', { name: 'Alles annuleren' }).click()
  await expect.poll(() => sent('POST /create/creation-1/cancel')).toHaveLength(1)
})

test('makes a look from an example, which the user can change and use again', async ({ page }) => {
  await page.goto('/#/create')
  await page.getByText('Inspiratie').click()
  await page.getByPlaceholder(/^Plak een link/).fill('youtu.be/abcdefghijk')
  await page.keyboard.press('Enter')
  await expect(page.getByText(/^De app bekijkt dit/)).toBeVisible()
  expect(sent('POST /create/inspiration')).toEqual([{ url: 'https://youtu.be/abcdefghijk' }])
  expect(sent('POST /create')).toEqual([])
  // Of a video by somebody else there is only the player, so no look is made of it.
  Object.assign(fake.inspirations[0]!, { status: 'ready', embed_url: '/media/fake/player.html' })
  await expect(page.getByText(/^YouTube staat niet toe dat de app deze video bekijkt/)).toBeVisible()
  await expect(page.getByTitle(/^YouTube-speler/)).toBeVisible()
  expect(sent('POST /create/look')).toEqual([])
  page.once('dialog', (dialog) => void dialog.accept('/a/schermafbeelding.png'))
  await page.getByRole('button', { name: 'Bestanden kiezen' }).click()
  await expect.poll(() => fake.inspirations.length).toBe(2)
  Object.assign(fake.inspirations[1]!, { status: 'ready', thumbnails: ['/media/fake/1.svg'] })
  await expect.poll(() => sent('POST /create/look')).toEqual([{ inspirations: ['inspiration-2'] }])

  const card = page.getByRole('region', { name: 'Stijl' })
  await expect(card).toContainText('avond · vol actie · hindernisbaan · dorp of stad')
  await card.getByRole('button', { name: 'Stijl wijzigen' }).click()
  await page.getByRole('dialog').getByLabel('Tijd van de dag').selectOption('night')
  await page.getByRole('dialog').getByRole('button', { name: 'Gebruiken' }).click()
  await expect(card).toContainText('nacht')

  await page.getByRole('button', { name: 'Zip wijzigen' }).click()
  await page.getByRole('dialog').getByLabel('Haar of hoofddeksel', { exact: true }).selectOption('hood')
  await page.getByRole('dialog').getByRole('button', { name: 'Bewaren bij Mijn personages' }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(sent('POST /create/characters')).toMatchObject([{ name: 'Zip', head: 'hood' }])

  await field(page).fill('een video over een toren')
  await page.getByRole('button', { name: 'Video maken', exact: true }).click()
  await expect.poll(() => sent('POST /create')).toMatchObject([
    {
      options: {
        look: { ...look, light: 'night' },
        characters: [{ ...character, head: 'hood' }],
        inspirations: ['inspiration-1', 'inspiration-2'],
      },
    },
  ])
  // For the next video of the series.
  await expect(card).toContainText('nacht')
})

test('asks before an AI on another computer sees a picture', async ({ page }) => {
  fake.answer('POST /create/inspiration', {
    status: 409,
    json: { detail: { code: 'ai_notice_required', message: '', provider: 'ollama', server: 'http://192.168.1.20:11434', about: 'pictures' } },
  })
  await page.goto('/#/create')
  await page.getByText('Inspiratie').click()
  page.once('dialog', (dialog) => void dialog.accept(filePath('kamer.png')))
  await page.getByRole('button', { name: 'Bestanden kiezen' }).click()
  const question = page.getByRole('dialog', { name: 'Mag een AI je voorbeelden zien?' })
  await expect(question).toContainText('http://192.168.1.20:11434')
  await question.getByRole('button', { name: 'Nee, zonder AI' }).click()
  await expect.poll(() => sent('POST /create/inspiration').at(-1)).toMatchObject({ pictures_to_ai: false })
})

test('a pasted screenshot and a dropped file are examples, not new projects', async ({ page }) => {
  await page.goto('/#/create')
  const files = await page.evaluateHandle(() => {
    const data = new DataTransfer()
    data.items.add(new File(['x'], 'scherm.png', { type: 'image/png' }))
    return data
  })
  await field(page).evaluate((element, data) => {
    element.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }))
  }, files)
  await expect.poll(() => sent('POST /create/inspiration/upload')).toHaveLength(1)
  await field(page).dispatchEvent('dragover', { dataTransfer: files })
  await expect(page.getByText('Laat los om als voorbeeld te gebruiken')).toBeVisible()
  await field(page).dispatchEvent('drop', { dataTransfer: files })
  await expect.poll(() => sent('POST /create/inspiration/upload')).toHaveLength(2)
  await expect(page).toHaveURL(/create$/)
})

test('waits for the voice of the user when they record it themselves', async ({ page }) => {
  fake.creations = [makeCreation({ videos: [makeVideo(0, { status: 'needs_voice', step: 'voice', story: makeStory(0) })] })]
  await page.goto('/#/create')
  await page.getByRole('button', { name: 'Je stem opnemen' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Toen hoorde hij zijn eigen stem.')
  page.once('dialog', (asked) => void asked.accept('/a/stem.wav'))
  await dialog.getByRole('button', { name: 'Geluidsbestand kiezen' }).click()
  await expect.poll(() => sent('POST /create/creation-1/videos/video-1/voice')).toEqual([{ path: '/a/stem.wav' }])
})

test('real pictures need a source once, and nothing is drawn in silence', async ({ page }) => {
  fake.plan = { ...fake.plan, subject: 'Social Media Kit', style: 'realistic' }
  for (const source of fake.choices.pictures) source.ready = source.id === 'drawn'
  await page.goto('/#/create')
  await field(page).fill('Een reclame voor mijn bedrijf "Social Media Kit"')
  const ways = page.getByRole('region', { name: 'Waar haalt de app echt beeld vandaan?' })
  await expect(ways).toContainText('Plak hem hier')
  await expect(ways.getByLabel('Sleutel voor Pexels')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Video maken', exact: true })).toBeDisabled()

  await ways.getByRole('button', { name: 'Toch getekend maken' }).click()
  await expect(ways).toBeHidden()
  await expect(understood(page).getByLabel('Stijl')).toHaveValue('drawn')
  await page.getByRole('button', { name: 'Video maken', exact: true }).click()
  await expect.poll(() => sent('POST /create')).toMatchObject([
    { plan: { style: 'drawn' }, options: { pictures: ['drawn'] } },
  ])
})

test('every voice reads the finished story, and one click changes the voice', async ({ page }) => {
  fake.ready = ['kitten:nl/sanne', 'kitten:nl/daan']
  fake.sets[0] = { ...fake.sets[0]!, state: 'ready', progress: 1 }
  fake.sets[1] = { ...fake.sets[1]!, state: 'coming', progress: 0.12 }
  fake.creations = [makeCreation({ status: 'done', job_id: 'job-1', videos: [doneVideo(0)] })]
  await page.goto('/#/create')
  const video = page.getByRole('article')
  await video.getByRole('button', { name: /^Stem kiezen voor/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Kies een stem' })
  await expect(dialog.getByRole('radio')).toHaveCount(8)
  const first = dialog.getByRole('region', { name: 'Past bij je video' })
  await expect(first).toContainText('Sanne')
  await expect(first).toContainText('Aanbevolen')
  await expect(first).toContainText('Nu in je video')
  await expect(dialog.getByRole('region', { name: 'Mannen' })).toContainText('Klaar')
  await expect(dialog.getByText('Komt eraan, 12%')).toHaveCount(2)
  await expect(dialog.getByRole('button', { name: /downloaden/i })).toHaveCount(0)

  // A voice that is still coming goes first, and its rules stand there before the first use.
  const use = dialog.getByRole('button', { name: 'Deze stem gebruiken' })
  await expect(use).toBeDisabled()
  await dialog.getByRole('radio', { name: /^Nora/ }).check()
  await expect.poll(() => sent('POST /create/voice-sets/first')).toEqual([{ ids: ['supertonic'] }])
  await expect(dialog.getByText(/regels van de maker/)).toBeVisible()
  await expect(dialog.getByText(/Discrimineer niemand/)).toBeAttached()
  await use.click()
  await expect
    .poll(() => sent('POST /create/creation-1/videos/video-1/speak'))
    .toEqual([
      {
        voice: { id: 'supertonic:nl/F1', speed: 1 },
        all: false,
        confirm_download: false,
        accept_terms: true,
      },
    ])
  await expect(dialog).toBeHidden()
})

test('a deleted voice only comes back after a click, and then the work goes on', async ({ page }) => {
  fake.sets[0] = { ...fake.sets[0]!, state: 'away', progress: 0 }
  const video = makeVideo(0, { status: 'cancelled', story: makeStory(0) })
  fake.creations = [makeCreation({ status: 'cancelled', videos: [video] })]
  const make = 'POST /create/creation-1/videos/video-1/make'
  fake.answer(make, {
    status: 409,
    json: { detail: { code: 'voice_download_required', message: '', sets: ['kitten'] } },
  })
  await page.goto('/#/create')
  await page.getByRole('button', { name: /De toren zonder uitgang.*maken$/ }).click()
  await page.getByRole('button', { name: 'Downloaden en verdergaan' }).click()
  await expect.poll(() => sent('POST /create/voice-sets')).toEqual([{ ids: ['kitten'] }])
  await expect.poll(() => sent(make)).toHaveLength(2)
})
