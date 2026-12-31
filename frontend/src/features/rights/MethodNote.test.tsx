import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { MethodNote } from './MethodNote'

afterEach(() => vi.unstubAllGlobals())

const ollama = { name: 'ollama', detail_code: 'ok', models: [{ id: 'model-x', name: 'x' }] }

function show(active_provider: string, base_url: string | null, provider: unknown = ollama) {
  const settings = {
    active_provider,
    providers: { [active_provider]: { model: 'model-x', base_url } },
    ai_receivers: { [active_provider]: { server: base_url, needs_notice: false } },
  }
  vi.stubGlobal('fetch', async (url: string) =>
    url === '/api/settings'
      ? Response.json(settings)
      : provider
        ? Response.json(provider)
        : new Promise(() => undefined),
  )
  function Dialog() {
    const [without, setWithout] = useState(false)
    return <MethodNote withoutAi={without} onWithoutAi={setWithout} />
  }
  render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient()}>
        <Dialog />
      </QueryClientProvider>
    </MemoryRouter>,
  )
}

async function noteFor(active_provider: string, base_url: string | null = null) {
  show(active_provider, base_url)
  const link = await screen.findByRole('link', { name: 'Andere manier kiezen' })
  expect(link.getAttribute('href')).toBe('/settings/ai')
  return link.parentElement!.textContent
}

describe('MethodNote', () => {
  it.each([
    ['quick', null],
    ['ollama', null],
    ['ollama', 'http://localhost:11434'],
    ['openai', 'http://127.0.0.1:1234/v1'],
  ])('says that everything stays here: %s at %s', async (provider, address) => {
    const text = await noteFor(provider, address)
    expect(text).toContain('Alles blijft op deze computer.')
    expect(text).not.toContain('Dit kost geld')
  })

  it.each([
    ['anthropic', null, 'Anthropic'],
    ['gemini', null, 'Google'],
    ['openai', null, 'OpenAI'],
    ['openai', 'https://ai.example.com/v1', 'ai.example.com'],
  ])('says where the text goes and that it costs money: %s at %s', async (...row) => {
    const [provider, address, service] = row
    const text = await noteFor(provider, address)
    expect(text).toContain('(model-x)')
    expect(text).toContain(`De tekst van de video gaat naar ${service}.`)
    expect(text).toContain(`${service} rekent het af op je eigen account`)
  })

  it('does not promise that text stays on this computer when it goes to another one', async () => {
    const text = await noteFor('ollama', 'http://192.168.1.5:11434')
    expect(text).toContain('192.168.1.5 en blijft binnen je eigen netwerk')
    expect(text).not.toContain('op deze computer')
  })

  it('warns before the start that Ollama does not answer, with two ways out', async () => {
    show('ollama', 'http://homeserver:11434', { ...ollama, detail_code: 'unreachable', models: [] })
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Ollama op homeserver:11434 antwoordt niet.')
    expect(screen.getByRole('link', { name: 'Oplossen' }).getAttribute('href')).toBe('/settings/ai')

    await userEvent.click(screen.getByRole('button', { name: 'Deze keer zonder AI' }))
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByText('Highlights kiezen zonder AI')).toBeTruthy()
    await userEvent.click(screen.getByRole('button', { name: 'Toch de AI gebruiken' }))
    expect(await screen.findByRole('alert')).toBeTruthy()
  })

  it('warns that the chosen model is gone', async () => {
    show('ollama', 'http://homeserver:11434', { ...ollama, models: [] })
    expect((await screen.findByRole('alert')).textContent).toContain('biedt het gekozen model')
  })

  it('does not hold anybody up while the check is slow', async () => {
    show('ollama', 'http://homeserver:11434', null)
    expect(await screen.findByRole('link', { name: 'Andere manier kiezen' })).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })
})
