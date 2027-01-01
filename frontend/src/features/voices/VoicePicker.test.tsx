import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { VoicePicker } from './VoicePicker'

afterEach(() => vi.unstubAllGlobals())

function show(total: number, count: number) {
  const voices = Array.from({ length: total }, (_, index) => ({
    ...{ id: `system:${index}`, source: 'system', name: `Stem ${index}`, description: '' },
    ...{ language: 'nl', gender: 'f', age: '', accent: '', styles: [], sample_url: '/x' },
  }))
  vi.stubGlobal('fetch', async (url: string) => {
    if (url === '/api/settings') {
      return Response.json({ create: { voice_count: count, favourite_voices: [] } })
    }
    const limit = Number(new URL(url, 'http://localhost').searchParams.get('limit'))
    return Response.json({ voices: voices.slice(0, limit), total, sources: [] })
  })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <VoicePicker language="nl" value={null} onChange={() => undefined} />
    </QueryClientProvider>,
  )
}

it('shows a few voices without anything to search, whatever the number says', async () => {
  show(4, 2)
  expect(await screen.findAllByRole('radio')).toHaveLength(4)
  expect(screen.getByText(/^Dit zijn de stemmen van je computer/)).toBeTruthy()
  expect(screen.queryByRole('searchbox')).toBeNull()
  expect(screen.queryByRole('slider')).toBeNull()
})

it('lets the user search in more than ten, and see as many as they want', async () => {
  show(14, 5)
  expect(await screen.findByRole('searchbox')).toBeTruthy()
  expect(await screen.findAllByRole('radio')).toHaveLength(5)
  expect(screen.getByRole('slider', { name: 'Stemmen om uit te kiezen' })).toBeTruthy()
})
