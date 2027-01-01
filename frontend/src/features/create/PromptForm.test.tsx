import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { CreateChoices, Plan } from '../../api/create'
import { choices as known, makeCreation } from '../../../e2e/fakeCreate'
import { picturesFor } from './options'
import { PromptForm } from './PromptForm'

const AD =
  'create an ad about my new company called "Social Media Kit", which is about teaching new Instagram users how to edit and capture their photos to make their photos more aesthetic.'
const GAME = 'a viral Roblox video with a story you come up with'

const source = (id: string, ready = true): CreateChoices['pictures'][number] => ({
  ...{ id, ready, error_code: null, needs_key: false, costs: false, online: false, synthetic: false },
})

/** The settings are those of a new user, so they say `pictures: ["drawn"]`. */
function show(prompt: string, style: Plan['style'], pexels: boolean) {
  const sent: { plan: Partial<Plan>; options: { pictures: string[] } }[] = []
  const pictures = [source('drawn'), source('own', false), source('pexels', pexels), source('ai_image', false), source('ai_video', false)]
  const plan = { ...makeCreation().plan, subject: prompt, style, language: 'en' }
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, options: RequestInit) => {
      const path = new URL(url, 'http://localhost').pathname.replace('/api', '')
      if (path === '/create' && options.method === 'POST') {
        sent.push(JSON.parse(String(options.body)))
        return Response.json(makeCreation(), { status: 201 })
      }
      if (path === '/create/choices') return Response.json({ ...known, pictures })
      if (path === '/create/understand') {
        return Response.json({ ...plan, stories: 20, longest_s: null, missing: [], voice_tone: '' })
      }
      if (path === '/create/voices') return Response.json({ voices: [], total: 0, sources: [] })
      if (path === '/settings') {
        return Response.json({
          general: { ai_notice_accepted: [], ai_pictures_accepted: [] },
          keys_present: {},
          key_servers: {},
          create: {
            ...{ voices: { en: null, nl: null }, speed: 1, own_voice: false, voice_count: 10 },
            ...{ favourite_voices: [], pictures: ['drawn'], image_service: null, sound: 'none' },
          },
        })
      }
      return Response.json([])
    }),
  )
  render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <PromptForm creations={[]} onStarted={() => undefined} />
      </QueryClientProvider>
    </MemoryRouter>,
  )
  return sent
}

const type = async (prompt: string) => {
  const field = screen.getByRole('textbox', { name: 'Wat voor video wil je?' })
  await userEvent.clear(field)
  await userEvent.click(field)
  await userEvent.paste(prompt)
  return screen.findByRole('combobox', { name: 'Stijl' })
}
const make = () => screen.getByRole('button', { name: 'Video maken' })

describe('the style of a prompt', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('makes the ad of the owner with real pictures, although the settings say drawn', async () => {
    const sent = show(AD, 'realistic', true)
    expect(await type(AD)).toHaveProperty('value', 'realistic')
    await waitFor(() => expect(make()).toHaveProperty('disabled', false))
    await userEvent.click(make())
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0]).toMatchObject({ plan: {}, options: { pictures: ['pexels'] } })
  })

  it('draws a Roblox prompt, also when there are real videos', async () => {
    const sent = show(GAME, 'drawn', true)
    expect(await type(GAME)).toHaveProperty('value', 'drawn')
    await waitFor(() => expect(make()).toHaveProperty('disabled', false))
    await userEvent.click(make())
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0]).toMatchObject({ plan: {}, options: { pictures: ['drawn'] } })
  })

  it('lets the user overrule it with one choice', async () => {
    const sent = show(AD, 'realistic', true)
    await userEvent.selectOptions(await type(AD), 'drawn')
    await userEvent.click(make())
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0]).toMatchObject({ plan: { style: 'drawn' }, options: { pictures: ['drawn'] } })
  })

  it('offers the ways out when there is no source, and never draws by itself', async () => {
    const sent = show(AD, 'realistic', false)
    await type(AD)
    await screen.findByRole('region', { name: 'Waar haalt de app echt beeld vandaan?' })
    expect(make()).toHaveProperty('disabled', true)

    await userEvent.click(screen.getByRole('button', { name: 'Toch getekend maken' }))
    await userEvent.click(make())
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(sent[0]).toMatchObject({ plan: { style: 'drawn' }, options: { pictures: ['drawn'] } })
  })

  it('keeps footage of the user and what they pay for, in the style that fits', () => {
    const sources = ['drawn', 'own', 'pexels', 'pixabay', 'ai_video'].map((id) => source(id))
    expect(picturesFor('drawn', ['own', 'pexels', 'ai_video', 'drawn'], sources)).toEqual(['own', 'drawn'])
    expect(picturesFor('realistic', ['ai_video', 'drawn'], sources)).toEqual(['ai_video'])
    expect(picturesFor('realistic', ['drawn'], sources)).toEqual(['pexels', 'pixabay'])
    expect(picturesFor('', ['pexels', 'drawn'], sources)).toEqual(['pexels', 'drawn'])
  })
})
