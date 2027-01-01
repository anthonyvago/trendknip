import { readFileSync } from 'node:fs'

import type { Page, Route } from '@playwright/test'

import type {
  CreateChoices,
  Creation,
  CreationOptions,
  CreationVideo,
  Plan,
  Story,
} from '../src/api/create'
import type { Character, Inspiration, Look } from '../src/api/look'
import type { Voice, VoiceDesign, VoiceList } from '../src/api/voices'
import { filePath } from './helpers'

/**
 * Imitates the routes of docs/API.md, "Videos from a prompt" and "Looks", for the tests of
 * the screen itself. The test decides what happens and when.
 */
const plan: Plan = {
  subject: 'Roblox',
  count: 1,
  seconds: 20,
  language: 'nl',
  different: true,
  tone: '',
  story: null,
  style: 'drawn',
  said: ['count', 'seconds'],
}

const options: CreationOptions = {
  voice: { kind: 'computer', id: 'nl-fien', speed: 1 },
  pictures: ['drawn'],
  sound: 'soft',
  look: null,
  characters: [],
  inspirations: [],
}

export const look: Look = {
  id: 'look-1',
  name: 'Blokkenstad',
  palette: {
    sky: '#6fb7e9',
    horizon: '#f3d9a4',
    ground: '#5b9a4b',
    light: '#ffe08a',
    accents: ['#d0452f', '#2f6fd0', '#f2b632'],
  },
  light: 'evening',
  weather: 'clear',
  mood: 'exciting',
  places: ['course', 'town'],
  camera: { height: 'normal', distance: 'normal', pace: 1 },
  shot_s: null,
  captions: null,
  tone: null,
  words: 'A blocky town in warm evening light.',
}

export const character: Character = {
  id: 'zip',
  name: 'Zip',
  skin: '#e0ac86',
  head: 'cap',
  hair_colour: '#d0452f',
  face: 'smile',
  jacket: '#2f6fd0',
  trousers: '#39434f',
  shoes: '#f1f1f1',
  bag: '#f2b632',
  size: 1,
}

const STORIES = [
  ['De toren zonder uitgang', 'Zip klom omhoog, maar de trap achter hem verdween.'],
  ['Wie bouwde de laatste brug?', 'Elke nacht kwam er een steen bij, en niemand wist van wie.'],
  [
    'De speler die nooit van zijn plek kwam en toch elke ochtend als eerste boven op de allerhoogste toren stond',
    'Mira telde de spelers op de server, en het waren er altijd één te veel.',
  ],
  ['Een schat onder de startlijn', 'De kaart wees naar de plek waar iedereen elke dag begon.'],
  ['Het spel dat terugpraatte', 'Het bord zei zijn naam, en die had hij nooit ingevuld.'],
] as const

export function makeStory(index: number): Story {
  const [title, first] = STORIES[index % STORIES.length]!
  const texts = [first, 'Hij keek naar beneden en zag alleen mist.', 'Toen hoorde hij zijn eigen stem.']
  return {
    title,
    description: `${title}. Een verzonnen verhaal.`,
    hashtags: ['verhaal', 'shorts'],
    hero: 'Zip',
    place: 'toren',
    ending: 'Hij was het zelf.',
    to_check: false,
    scenes: texts.map((text, scene) => ({
      id: `scene-${index}-${scene}`,
      text,
      wish: 'a tall blocky tower in the mist',
      title: '',
      shows: null,
      start_s: null,
      end_s: null,
      picture: {
        source: 'drawn',
        ref: `${index}-${scene}`,
        kind: 'image',
        from_s: 0,
        credit: '',
        chosen: false,
        synthetic: false,
        error_code: '',
        thumbnail_url: `/media/fake/${(index * 3 + scene) % 7}.svg`,
      },
    })),
  }
}

export const makeVideo = (index: number, part: Partial<CreationVideo> = {}): CreationVideo => ({
  id: `video-${index + 1}`,
  position: index + 1,
  status: 'waiting',
  step: '',
  step_done: 0,
  step_of: 0,
  waits: false,
  error_code: null,
  outdated: false,
  disclose: false,
  voice: { id: 'nl-fien', name: 'Fien', source: 'system' },
  can_undo_voice: false,
  story: null,
  clip_id: null,
  preview: null,
  ...part,
})

export const doneVideo = (index: number): CreationVideo =>
  makeVideo(index, {
    status: 'done',
    step: 'video',
    story: makeStory(index),
    clip_id: `clip-${index + 1}`,
    preview: { url: '/media/fake/video.mp4', start_s: index, end_s: index + 3 },
  })

export const makeCreation = (part: Partial<Creation> = {}): Creation => ({
  id: 'creation-1',
  prompt: 'Een Roblox-video van ongeveer 20 seconden, verzin zelf een verhaal',
  plan,
  options,
  status: 'working',
  cost: null,
  job_id: null,
  created_at: '2026-12-31T18:00:00Z',
  videos: [makeVideo(0)],
  ...part,
})

export const choices: CreateChoices = {
  writer: {
    provider: 'ollama',
    model: 'gemma3:4b',
    server: 'http://192.168.1.20:11434',
    ready: true,
    error_code: null,
    notice: false,
  },
  voices: [
    { id: 'en-emma', name: 'Emma', language: 'en', gender: 'f', sample_url: '/media/fake/emma.wav' },
    { id: 'nl-fien', name: 'Fien', language: 'nl', gender: 'f', sample_url: '/media/fake/fien.wav' },
    { id: 'nl-daan', name: 'Daan', language: 'nl', gender: 'm', sample_url: null },
  ],
  voice_model: null,
  pictures: [
    { id: 'drawn', ready: true, error_code: null, needs_key: false, costs: false, online: false, synthetic: false },
    { id: 'own', ready: true, error_code: null, needs_key: false, costs: false, online: false, synthetic: false },
    { id: 'pexels', ready: false, error_code: 'key_missing', needs_key: true, costs: false, online: true, synthetic: false },
    { id: 'ai_image', ready: true, error_code: null, needs_key: true, costs: true, online: true, synthetic: true },
    { id: 'ai_video', ready: false, error_code: 'ai_video_no_key', needs_key: true, costs: true, online: true, synthetic: true },
  ],
}

const picture = (shade: number) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="270" height="480"><rect width="270" height="480" fill="hsl(${200 + shade * 24} 45% 62%)"/><rect y="330" width="270" height="150" fill="hsl(${100 + shade * 10} 35% 42%)"/><rect x="${70 + shade * 8}" y="190" width="90" height="150" fill="hsl(${20 + shade * 30} 60% 48%)"/></svg>`
const figure = ({ jacket, trousers, skin, hair_colour, bag }: Character) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="200" height="400">${bag ? `<rect x="36" y="130" width="128" height="110" fill="${bag}"/>` : ''}<rect x="60" y="40" width="80" height="80" fill="${skin}"/><rect x="56" y="24" width="88" height="30" fill="${hair_colour}"/><rect x="50" y="122" width="100" height="120" fill="${jacket}"/><rect x="54" y="242" width="92" height="120" fill="${trousers}"/></svg>`

const STYLES = ['warm', 'calm', 'lively', 'deep', 'friendly']
/** Two voices of the computer, and as many of a service as asked for. */
const voiceList = (language: 'en' | 'nl', limit: number, human: boolean): VoiceList => {
  const own = choices.voices
    .filter((voice) => voice.language === language)
    .map(({ id, name, gender, sample_url }): Voice => ({
      ...{ id, name, gender, sample_url, language, source: 'system', paid: false, age: '' },
      ...{ description: '', accent: '', styles: [], price_per_1000: null, sample_cost: null },
    }))
  const others = Array.from({ length: human ? 60 : 0 }, (_, index): Voice => ({
    ...{ id: `human-${index}`, name: `Stem ${index + 1}`, language, paid: true, description: '' },
    source: index % 3 ? 'elevenlabs' : 'gemini',
    gender: index % 2 ? 'm' : 'f',
    age: index % 4 ? 'young' : 'middle',
    accent: index % 5 ? 'american' : 'british',
    styles: [STYLES[index % STYLES.length]!],
    price_per_1000: 0.08,
    sample_url: index % 3 ? '/media/fake/stem.wav' : null,
    sample_cost: index % 3 ? null : 0.01,
  }))
  const source = { error_code: null, needs_key: true, costs: true, plan: '' as const }
  return {
    voices: [...others, ...own].slice(0, limit),
    total: others.length + own.length,
    sources: [
      { ...source, id: 'elevenlabs', ready: human, count: 40, plan: human ? 'free' : '' },
      { ...source, id: 'gemini', ready: human, count: 20 },
      { ...source, id: 'system', ready: true, count: own.length, needs_key: false, costs: false },
    ],
  }
}

/** What the field for describing a voice starts with. */
const voiceDesign = (ready: boolean): VoiceDesign => ({
  description: 'Een vriendelijke, heldere stem van een jonge vrouw',
  text: 'Je kent dat gevoel. Je foto was mooi, tot je hem zag.',
  services: [
    {
      id: 'elevenlabs',
      ready,
      error_code: ready ? null : 'voice_no_key',
      previews: 3,
      cost: 0.01,
      knows_price: true,
      says_text: true,
      plan: ready ? 'free' : '',
      places: ready ? { used: 1, total: 3 } : null,
    },
  ],
})

export interface FakeCreate {
  /** A service with human voices is connected. */
  humanVoices: boolean
  choices: CreateChoices
  creations: Creation[]
  plan: Plan
  inspirations: Inspiration[]
  /** What the screen sent, such as `POST /create`. */
  calls: { call: string; body: unknown }[]
  /** Answers one call in another way. */
  answer: (call: string, reply: { status: number; json?: unknown }) => void
}

export async function fakeCreate(page: Page): Promise<FakeCreate> {
  const special = new Map<string, { status: number; json?: unknown }>()
  const saved: Record<string, unknown[]> = { looks: [], characters: [] }
  const fake: FakeCreate = {
    humanVoices: false,
    choices: structuredClone(choices),
    creations: [],
    plan: { ...plan },
    inspirations: [],
    calls: [],
    answer: (call, reply) => void special.set(call, reply),
  }
  const reply = (route: Route, json: unknown, status = 200) =>
    route.fulfill({ status, json, headers: { 'Access-Control-Allow-Origin': '*' } })

  await page.route('**/media/fake/*', (route) => {
    const file = new URL(route.request().url()).pathname.split('/').at(-1)!
    if (file.endsWith('.svg')) {
      return route.fulfill({ contentType: 'image/svg+xml', body: picture(Number.parseInt(file)) })
    }
    if (file.endsWith('.mp4')) {
      return route.fulfill({ contentType: 'video/mp4', body: readFileSync(filePath('video.mp4')) })
    }
    return route.fulfill({ status: 404 })
  })
  await page.route(/\/api\/create(\/|\?|$)/, async (route) => {
    const request = route.request()
    if (request.method() === 'OPTIONS') return route.fallback()
    const path = new URL(request.url()).pathname.replace('/api', '')
    const call = `${request.method()} ${path}`
    const isForm = request.headers()['content-type']?.startsWith('multipart/')
    const body = isForm ? 'form' : (request.postDataJSON() as Record<string, unknown> | null)
    if (request.method() !== 'GET' && !path.endsWith('/understand') && !path.endsWith('/figure')) {
      fake.calls.push({ call, body })
    }
    const other = special.get(call)
    if (other) {
      special.delete(call)
      if (other.status >= 400) return reply(route, other.json, other.status)
    }
    if (path === '/create/choices') return reply(route, fake.choices)
    if (path === '/create/voices') {
      const query = new URL(request.url()).searchParams
      const language = query.get('language') as 'en' | 'nl'
      return reply(route, voiceList(language, Number(query.get('limit')), fake.humanVoices))
    }
    if (path === '/create/voices/made' || path === '/create/footage') return reply(route, [])
    if (path === '/create/voices/design/start') {
      return reply(route, voiceDesign(fake.humanVoices))
    }
    if (path === '/create/voices/design') {
      return reply(
        route,
        [1, 2, 3].map((number) => ({ id: `new-${number}`, sample_url: `/media/fake/${number}.mp4` })),
      )
    }
    if (path === '/create/understand') return reply(route, fake.plan)
    if (path === '/create/figure') {
      const headers = { 'Access-Control-Allow-Origin': '*' }
      const drawn = figure(body as unknown as Character)
      return route.fulfill({ contentType: 'image/svg+xml', body: drawn, headers })
    }
    if (path === '/create/look') return reply(route, { look, characters: [character] })
    if (path.startsWith('/create/inspiration')) {
      const id = path.split('/')[3]
      if (request.method() === 'POST') {
        const { url = null, path: file = '' } = (isForm ? {} : body) as { url?: string; path?: string }
        const added: Inspiration = {
          id: `inspiration-${fake.inspirations.length + 1}`,
          kind: url ? 'link' : 'picture',
          name: url ? 'Bouwen in een blokkenwereld' : file.split('/').at(-1) || 'screenshot.png',
          url,
          status: 'reading',
          error_code: null,
          limited: Boolean(url),
          seen_by_ai: false,
          thumbnails: [],
          embed_url: null,
        }
        fake.inspirations.push(added)
        return reply(route, added, 201)
      }
      const found = fake.inspirations.find((item) => item.id === id)
      return found ? reply(route, found) : reply(route, { detail: { code: 'not_found' } }, 404)
    }
    const kind = path.split('/')[2]
    if (kind === 'looks' || kind === 'characters') {
      if (request.method() === 'GET') return reply(route, saved[kind])
      saved[kind] = [...saved[kind]!, body]
      return reply(route, body, 201)
    }
    if (call === 'POST /create') {
      const count = fake.plan.count
      const creation = makeCreation({
        id: `creation-${fake.creations.length + 1}`,
        prompt: String((body as Record<string, unknown>).prompt),
        plan: fake.plan,
        videos: Array.from({ length: count }, (_, index) => makeVideo(index)),
      })
      fake.creations.unshift(creation)
      return reply(route, creation, 201)
    }
    if (call === 'GET /create') return reply(route, fake.creations)
    return reply(route, fake.creations[0] ?? {})
  })
  return fake
}
