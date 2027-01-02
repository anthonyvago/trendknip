import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import { OldKeys } from './OldKeys'

afterEach(() => vi.unstubAllGlobals())

it('shows the keys that are not used any more until each is removed', async () => {
  let keys = ['openai', 'elevenlabs_api_key']
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, options: RequestInit) => {
      if (options.method === 'DELETE') {
        keys = keys.filter((name) => !url.endsWith(`/secrets/${name}`))
        return new Response(null, { status: 204 })
      }
      return Response.json({ old_keys: keys })
    }),
  )
  render(
    <QueryClientProvider client={new QueryClient()}>
      <OldKeys />
    </QueryClientProvider>,
  )
  await screen.findByRole('heading', { name: 'Sleutels die de app niet meer gebruikt' })
  await userEvent.click(screen.getByRole('button', { name: 'Sleutel voor OpenAI verwijderen' }))
  await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(1))
  await userEvent.click(screen.getByRole('button', { name: 'Sleutel voor ElevenLabs verwijderen' }))
  await waitFor(() => expect(screen.queryByRole('heading')).toBeNull())
})
