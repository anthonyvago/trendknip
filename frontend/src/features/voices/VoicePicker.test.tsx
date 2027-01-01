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
const SETS = [
  { id: 'kitten', model_id: 'voices-kitten', size_bytes: 97_503_803, installed: true, needs_terms: false },
  { id: 'supertonic', model_id: 'voices-supertonic', size_bytes: 401_291_751, installed: false, needs_terms: true },
  { id: 'pokka', model_id: 'voices-pokka', size_bytes: 491_665_876, installed: false, needs_terms: false },
]

function show(story: boolean) {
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
    if (url.startsWith('/api/create/voices')) return Response.json({ voices: VOICES, sets: SETS })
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

it('downloads everything that is missing in one click, with the rules next to it', async () => {
  const { calls } = show(false)
  const button = await screen.findByRole('button', { name: /^Alle stemmen downloaden \(893\sMB\)$/ })
  expect(screen.getByText(/regels van de maker/)).toBeTruthy()
  await userEvent.click(button)
  expect(calls).toEqual(['/api/create/voice-sets {"ids":["supertonic","pokka"]}'])
})
