import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import * as bridge from '../api/bridge'
import { request } from '../api/client'
import { ExportFolder } from './ExportFolder'

vi.mock('../api/client', async (original) => ({ ...(await original<object>()), request: vi.fn() }))
vi.mock('../api/bridge')

const OLD = '/Users/jan/Library/Application Support/TrendKnip/exports'
const VIDEOS = '/Users/jan/Movies/TrendKnip'

let folder: { path: string; suggested: string | null }
beforeEach(() => {
  folder = { path: OLD, suggested: VIDEOS }
  vi.mocked(request).mockImplementation((method, path, body) => {
    if (path === '/api/exports/folder') return Promise.resolve({ show: `${OLD}/clip.mp4` })
    if (method === 'PUT') {
      const { default_folder } = (body as { export: { default_folder: string } }).export
      folder = { path: default_folder === 'videos' ? VIDEOS : OLD, suggested: null }
    }
    return Promise.resolve({ export_folder: folder })
  })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ExportFolder />
    </QueryClientProvider>,
  )
})

it('shows the whole path and opens it', async () => {
  expect(await screen.findByText(OLD)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Map openen' }))
  await waitFor(() => expect(bridge.reveal).toHaveBeenCalledWith(`${OLD}/clip.mp4`))
})

it.each([
  ['Zet nieuwe clips bij mijn video’s', VIDEOS],
  ['Laat zo', OLD],
])('asks once, with the answer "%s"', async (answer, path) => {
  fireEvent.click(await screen.findByRole('button', { name: answer }))

  expect(await screen.findByText(path)).toBeTruthy()
  await waitFor(() => expect(screen.queryByRole('region')).toBeNull())
})
