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
  await page.keyboard.press('Control+Enter')

  // The plan has nothing that the user did not say. The voice is the one on the screen.
  await expect.poll(() => sent('POST /create')).toMatchObject([
    {
      prompt: 'Een Roblox-video, ongeveer 20 seconden, verzin zelf iets',
      plan: {},
      options: { voice: { kind: 'computer', name: 'Fien' } },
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
  await line.getByRole('button', { name: 'Stem: Emma' }).click()
  const voices = page.getByRole('dialog', { name: 'Kies een stem' })
  await expect(voices.getByRole('button', { name: 'Luisteren naar Emma' })).toBeEnabled()
  await expect(voices).toContainText('Dit zijn de stemmen van je computer.')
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
      options: { voice: { id: 'en-emma' }, pictures: ['own', 'drawn'] },
    },
  ])
})

test('without an AI it says what helps, and makes the story of the user', async ({ page }) => {
  fake.choices.writer = { ...fake.choices.writer, provider: 'quick', ready: false, error_code: 'writer_missing' }
  await page.goto('/#/create')
  await field(page).fill('een video over de zee')
  await expect(page.getByRole('button', { name: 'Video maken', exact: true })).toBeDisabled()
  await expect(page.getByRole('link', { name: 'AI kiezen' })).toHaveAttribute('href', '#/settings/ai')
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

test('spends nothing before the user agreed', async ({ page }) => {
  fake.creations = [
    makeCreation({
      status: 'asks',
      cost: { currency: 'USD', amount: 1.2, exact: false, items: [{ source: 'ai_image', count: 30, amount: 1.2 }] },
      videos: [makeVideo(0, { story: makeStory(0) })],
    }),
  ]
  await page.goto('/#/create')
  const question = page.getByRole('region', { name: 'Kosten' })
  await expect(question).toContainText(/ongeveer US\$\s1,20/)
  await expect(question).toContainText('30 beelden van Plaatjes van een AI')
  await expect(page.getByRole('article')).toContainText('Wacht op je antwoord over de kosten')
  expect(fake.calls).toEqual([])
  await question.getByRole('button', { name: 'Verder zonder betaald beeld' }).click()
  await expect.poll(() => sent('POST /create/creation-1/cost')).toEqual([{ accepted: false }])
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
    json: { detail: { code: 'ai_notice_required', message: '', provider: 'openai', server: 'https://api.openai.com', about: 'pictures' } },
  })
  await page.goto('/#/create')
  await page.getByText('Inspiratie').click()
  page.once('dialog', (dialog) => void dialog.accept(filePath('kamer.png')))
  await page.getByRole('button', { name: 'Bestanden kiezen' }).click()
  const question = page.getByRole('dialog', { name: 'Mag een AI je voorbeelden zien?' })
  await expect(question).toContainText('https://api.openai.com')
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
