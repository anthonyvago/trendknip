import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import type { RightsSource } from '../../api/rights'
import { RightsForm } from './RightsForm'

const upload: RightsSource = { id: 's1', video_id: null, file_state: 'present', rights: null }

afterEach(() => vi.unstubAllGlobals())

it('stores the choice for a local file, then continues with the source', async () => {
  const fetchMock = vi.fn<typeof fetch>(async () => Response.json({ ...upload, title: 'x' }))
  vi.stubGlobal('fetch', fetchMock)
  const onConfirmed = vi.fn()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RightsForm source={upload} onConfirmed={onConfirmed} />
    </QueryClientProvider>,
  )
  const start = screen.getByRole('button', { name: 'Highlights zoeken' })
  expect(start).toHaveProperty('disabled', true)
  // Only YouTube can tell that a video is Creative Commons.
  expect(screen.getByLabelText('De video is Creative Commons')).toHaveProperty('disabled', true)

  await userEvent.click(screen.getByLabelText('Ik heb toestemming'))
  await userEvent.type(screen.getByLabelText('Waar blijkt de toestemming uit?'), ' Mail ')
  await userEvent.click(start)
  await vi.waitFor(() => expect(onConfirmed).toHaveBeenCalledOnce())
  const [url, init] = fetchMock.mock.calls[0]!
  expect([url, init?.method, init?.body]).toEqual([
    '/api/sources/s1/rights',
    'PUT',
    JSON.stringify({ basis: 'permission', note: 'Mail' }),
  ])
})
