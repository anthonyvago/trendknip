import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import type { Voice } from '../../api/voices'
import { StoryVoicePicker, VoicePicker } from './VoicePicker'

afterEach(() => vi.unstubAllGlobals())

const voice = (id: string, name: string, gender: 'f' | 'm', accent = '', ...styles: string[]): Voice => ({
  ...{ id, name, gender, accent, styles, language: 'en', sample_url: `/media/${name}` },
  source: id.split(':')[0] as Voice['source'],
})
const VOICES = [
  voice('kitten:en/danny', 'Danny', 'm', 'american', 'friendly'),
  voice('kitten:en/grace', 'Grace', 'f', 'american', 'warm'),
  voice('kitten:en/otis', 'Otis', 'm', 'american', 'deep'),
  voice('supertonic:en/F1', 'Nora', 'f', 'american', 'clear'),
  voice('pokka:en/en-gb-m', 'Oliver', 'm', 'british', 'deep'),
  voice('system:David', 'David', 'm'),
]
const set = (id: string, size_bytes: number, state: string, accepted = true) => ({
  ...{ id, model_id: `voices-${id}`, size_bytes, state, progress: 0.4, accepted },
  ...{ needed_bytes: null, free_bytes: null, needs_terms: id === 'supertonic' },
})
const COMING = [
  set('kitten', 97_503_803, 'ready'),
  set('supertonic', 401_291_751, 'coming', false),
  set('pokka', 491_665_876, 'queued'),
]

function show(story: boolean, sets = COMING, automatic = true) {
  const calls: string[] = []
  const played: string[] = []
  vi.stubGlobal(
    'Audio',
    class {
      onended = null
      constructor(url: string) {
        played.push(url)
      }
      play = async () => undefined
      pause = () => undefined
    },
  )
  URL.createObjectURL = () => 'blob:own-story'
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (options.method === 'POST') calls.push(`${url} ${String(options.body)}`)
    if (url.startsWith('/api/create/voice-sets')) return Response.json({ automatic, sets })
    if (url.startsWith('/api/create/voices')) return Response.json(VOICES)
    if (url === '/api/settings') {
      return Response.json({ create: { favourite_voices: ['kitten:en/otis'] } })
    }
    if (url.endsWith('/readings')) return Response.json({ ready: ['kitten:en/danny'] })
    if (url.endsWith('/sample')) return new Response('sound')
    return Response.json([])
  })
  const chosen = { value: 'kitten:en/grace', onChange: () => undefined, language: 'en' as const }
  render(
    <QueryClientProvider client={new QueryClient()}>
      {story ? (
        <StoryVoicePicker
          {...chosen}
          creationId="c"
          videoId="v"
          now="kitten:en/grace"
          recommended="kitten:en/danny"
        />
      ) : (
        <VoicePicker {...chosen} />
      )}
    </QueryClientProvider>,
  )
  return { calls, played }
}

const names = (group: string) =>
  within(screen.getByRole('region', { name: group }))
    .getAllByRole('radio')
    .map((radio) => radio.closest('label')!.querySelector('.font-medium')!.textContent)

it('shows every voice, the one in use and the recommended one first', async () => {
  show(true)
  expect(await screen.findAllByRole('radio')).toHaveLength(6)
  expect(names('Past bij je video')).toEqual(['Grace', 'Danny'])
  await waitFor(() => expect(names('Favorieten')).toEqual(['Otis']))
  expect(names('Vrouwen')).toEqual(['Nora'])
  expect(names('Brits accent')).toEqual(['Oliver'])
  expect(names('Stemmen van Windows of macOS')).toEqual(['David'])
  expect(screen.getByText('Nu in je video')).toBeTruthy()
  expect(screen.getByText('Aanbevolen')).toBeTruthy()
  expect(await screen.findAllByText('Klaar')).toHaveLength(1)
})

it('finds a voice by how it sounds', async () => {
  show(false)
  await userEvent.type(await screen.findByRole('searchbox'), 'man diep')
  expect(screen.getAllByRole('radio')).toHaveLength(2)
})

it('plays the own story, and a sample as long as the voice is not there', async () => {
  const { calls, played } = show(true)
  await userEvent.click(await screen.findByRole('button', { name: 'Luisteren naar Danny' }))
  await waitFor(() => expect(played).toEqual(['blob:own-story']))
  expect(calls).toEqual(['/api/create/c/videos/v/sample {"voice_id":"kitten:en/danny"}'])
  await userEvent.click(screen.getByRole('button', { name: 'Luisteren naar Oliver' }))
  await waitFor(() => expect(played.at(-1)).toBe('/media/Oliver'))
})

it('says how far a voice is, without anything to click for it', async () => {
  const { calls } = show(false)
  expect(await screen.findByText('Komt eraan, 40%')).toBeTruthy()
  expect(screen.getByText('Komt eraan')).toBeTruthy()
  expect(screen.queryByRole('button', { name: /download/i })).toBeNull()
  await userEvent.click(screen.getByRole('radio', { name: /^Oliver/ }))
  await waitFor(() => expect(calls).toEqual(['/api/create/voice-sets/first {"ids":["pokka"]}']))
})

it('plays a sample of a voice whose rules were not accepted, although it is there', async () => {
  const { calls, played } = show(true, [set('supertonic', 1, 'ready', false)])
  await userEvent.click(await screen.findByRole('button', { name: 'Luisteren naar Nora' }))
  await waitFor(() => expect(played).toEqual(['/media/Nora']))
  expect(calls).toEqual([])
})

it('says plainly that the disk is too full', async () => {
  const short = { ...set('pokka', 1, 'no_space'), needed_bytes: 4e9, free_bytes: 3e9 }
  show(false, [{ ...short, needed_bytes: 4e9, free_bytes: 3e9 } as never])
  expect(await screen.findByText(/te weinig ruimte\. Maak 1\sGB vrij/)).toBeTruthy()
})

it('with the switch off, downloads what is missing in one click', async () => {
  const sets = [set('kitten', 97_503_803, 'ready'), set('pokka', 491_665_876, 'away')]
  const { calls } = show(false, sets, false)
  await userEvent.click(
    await screen.findByRole('button', { name: /^Alle stemmen downloaden \(492\sMB\)$/ }),
  )
  expect(calls).toEqual(['/api/create/voice-sets {"ids":["pokka"]}'])
})
