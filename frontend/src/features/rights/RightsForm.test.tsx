import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'

import { RightsForm } from './RightsForm'
import { makeSource } from './testData'

const upload = makeSource()

afterEach(() => vi.unstubAllGlobals())

it('stores the choice for a local file, then continues with the source', async () => {
  const fetchMock = vi.fn<typeof fetch>(async () => Response.json(upload))
  vi.stubGlobal('fetch', fetchMock)
  const onConfirmed = vi.fn()
  render(
    <MemoryRouter>
    <QueryClientProvider client={new QueryClient()}>
      <RightsForm source={upload} onConfirmed={onConfirmed} />
    </QueryClientProvider>
    </MemoryRouter>,
  )
  const start = screen.getByRole('button', { name: 'Highlights zoeken' })
  expect(start).toHaveProperty('disabled', true)
  // Only YouTube can tell that a video is Creative Commons.
  expect(screen.queryByLabelText('De video is Creative Commons')).toBeNull()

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
