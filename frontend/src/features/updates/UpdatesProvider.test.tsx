import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'

import * as bridge from '../../api/bridge'
import { ApiError, request } from '../../api/client'
import { translate } from '../../i18n'
import { AppUpdate } from './AppUpdate'
import { UpdatesProvider } from './UpdatesProvider'

vi.mock('../../api/bridge')
vi.mock('../../api/client', async (original) => ({
  ...(await original<typeof import('../../api/client')>()),
  request: vi.fn(),
}))

const update = { version: '9.9.9', notes: null, date: null }
const IDLE_YTDLP = { active: '1', bundled: '1', latest: null, previous: null, state: 'idle' }

let answers: Record<string, unknown>
const posted = () => vi.mocked(request).mock.calls.filter(([method]) => method === 'POST').map(([, , body]) => body)

function start(updates: object, youtube_enabled = false) {
  answers['/api/settings'] = {
    updates: { auto_check: true, auto_download: false, channel: 'beta', ...updates },
    imports: { youtube_enabled },
  }
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queries}>
      <UpdatesProvider>
        <AppUpdate version="1.0.0" />
      </UpdatesProvider>
    </QueryClientProvider>,
  )
  return queries
}
const button = (key: Parameters<typeof translate>[1]) =>
  screen.findByRole('button', { name: translate('nl', key) })

beforeEach(() => {
  vi.resetAllMocks()
  answers = {
    '/api/health': { running_job: null, queued: 0 },
    '/api/exports/tasks': [{ status: 'done' }],
    '/api/models': [{ download: null }],
    '/api/updates': { ytdlp: IDLE_YTDLP },
  }
  vi.mocked(request).mockImplementation((_, path) => {
    const answer = answers[path]
    return answer instanceof Error ? Promise.reject(answer) : Promise.resolve(answer)
  })
  vi.mocked(bridge.checkForUpdate).mockResolvedValue(update)
  vi.mocked(bridge.downloadUpdate).mockResolvedValue()
  vi.mocked(bridge.installUpdate).mockResolvedValue()
})

it('checks at the start, once, on the chosen channel, and leaves the rest to the user', async () => {
  start({})
  await button('updates.download')
  expect(bridge.checkForUpdate).toHaveBeenCalledExactlyOnceWith('beta')
  expect(bridge.downloadUpdate).not.toHaveBeenCalled()
})

it('does nothing by itself when that is off', async () => {
  start({ auto_check: false, auto_download: true }, true)
  await button('updates.check')
  await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
  expect(bridge.checkForUpdate).not.toHaveBeenCalled()
  expect(posted()).toEqual([])
})

it('downloads by itself when the user wants that, but never installs', async () => {
  start({ auto_download: true })
  await button('updates.install')
  expect(bridge.downloadUpdate).toHaveBeenCalledOnce()
  expect(bridge.installUpdate).not.toHaveBeenCalled()
})

it('forgets a downloaded update when the user chooses another channel', async () => {
  const queries = start({ auto_download: true })
  await button('updates.install')
  vi.mocked(bridge.checkForUpdate).mockResolvedValue(null)
  act(() => {
    queries.setQueryData<{ updates: object }>(['settings'], (old) => ({
      ...old!,
      updates: { auto_check: true, auto_download: true, channel: 'stable' },
    }))
  })
  await screen.findByText(translate('nl', 'updates.current'))
  expect(vi.mocked(bridge.checkForUpdate).mock.calls).toEqual([['beta'], ['stable']])
})

it('stays silent when the automatic check fails', async () => {
  vi.mocked(bridge.checkForUpdate).mockRejectedValue('check_failed')
  start({})
  await waitFor(() => expect(bridge.checkForUpdate).toHaveBeenCalledOnce())
  await userEvent.click(await button('updates.check'))
  await screen.findByText(translate('nl', 'updates.error.check_failed'))
  expect(bridge.checkForUpdate).toHaveBeenCalledTimes(2)
})

it.each([
  ['an analysis', '/api/health', { running_job: 'x', queued: 0 }],
  ['a waiting analysis', '/api/health', { running_job: null, queued: 1 }],
  ['an export', '/api/exports/tasks', [{ status: 'running' }]],
  ['a model download', '/api/models', [{ download: { progress: 0.2, error_code: null } }]],
  ['a yt-dlp update', '/api/updates', { ytdlp: { ...IDLE_YTDLP, state: 'testing' } }],
])('does not install during %s', async (_, path, answer) => {
  answers[path] = answer
  start({ auto_download: true })
  await userEvent.click(await button('updates.install'))
  await screen.findByText(translate('nl', 'updates.busy'))
  expect(bridge.installUpdate).not.toHaveBeenCalled()

  Object.assign(answers, {
    '/api/health': { running_job: null, queued: 0 },
    '/api/exports/tasks': [],
    '/api/models': [],
    '/api/updates': { ytdlp: IDLE_YTDLP },
  })
  await userEvent.click(await button('updates.install'))
  await waitFor(() => expect(bridge.installUpdate).toHaveBeenCalledOnce())
})

it('does not install when it cannot tell whether something runs', async () => {
  answers['/api/exports/tasks'] = new ApiError(500, 'unknown', '')
  start({ auto_download: true })
  await userEvent.click(await button('updates.install'))
  await screen.findByText(translate('nl', 'customise.updates.unknownWork'))
  expect(bridge.installUpdate).not.toHaveBeenCalled()
})

it('installs when the backend is gone, because an update may repair it', async () => {
  start({ auto_download: true })
  await button('updates.install')
  answers['/api/health'] = new ApiError(0, 'backend_unreachable', '')
  await userEvent.click(await button('updates.install'))
  await waitFor(() => expect(bridge.installUpdate).toHaveBeenCalledOnce())
})

it('updates yt-dlp by itself only when nothing runs', async () => {
  const found = { ytdlp: { ...IDLE_YTDLP, latest: '2' } }
  answers['/api/updates'] = found
  start({ auto_download: true }, true)
  await waitFor(() => expect(posted()).toEqual([{ action: 'check' }, { action: 'update' }]))
})

it('leaves yt-dlp alone during an analysis', async () => {
  answers['/api/updates'] = { ytdlp: { ...IDLE_YTDLP, latest: '2' } }
  answers['/api/health'] = { running_job: 'x', queued: 0 }
  start({ auto_download: true }, true)
  await waitFor(() => expect(posted()).toEqual([{ action: 'check' }]))
  await act(() => new Promise((resolve) => setTimeout(resolve, 30)))
  expect(posted()).toEqual([{ action: 'check' }])
})
