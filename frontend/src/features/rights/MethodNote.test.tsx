import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { MethodNote } from './MethodNote'

afterEach(() => vi.unstubAllGlobals())

async function noteFor(active_provider: string, base_url: string | null = null) {
  const providers = { [active_provider]: { model: 'model-x', base_url } }
  vi.stubGlobal('fetch', async () => Response.json({ active_provider, providers }))
  render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient()}>
        <MethodNote />
      </QueryClientProvider>
    </MemoryRouter>,
  )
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
})
