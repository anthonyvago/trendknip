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
const YTDLP = { active: '1', latest: '2', update_available: true, rejected: false, state: 'idle', checked_at: null as string | null }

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
    '/api/health': { busy: false },
    '/api/updates': { ytdlp: YTDLP },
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

it('does not install while something runs, and says so for as long as that is true', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ['setInterval', 'clearInterval'] })
  answers['/api/health'] = { busy: true }
  start({ auto_download: true })
  await userEvent.click(await button('updates.install'))
  const message = await screen.findByText(translate('nl', 'updates.busy'))
  expect(bridge.installUpdate).not.toHaveBeenCalled()

  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(message.isConnected).toBe(true)
  answers['/api/health'] = { busy: false }
  await act(() => vi.advanceTimersByTimeAsync(4000))
  await waitFor(() => expect(message.isConnected).toBe(false))
  expect(bridge.installUpdate).not.toHaveBeenCalled()

  await userEvent.click(await button('updates.install'))
  await waitFor(() => expect(bridge.installUpdate).toHaveBeenCalledOnce())
  vi.useRealTimers()
})

it.each([
  ['an error', new ApiError(500, 'internal', '')],
  ['no answer', new ApiError(0, 'backend_unreachable', '')],
])('does not install when the backend gives %s', async (_, error) => {
  answers['/api/health'] = error
  start({ auto_download: true })
  await userEvent.click(await button('updates.install'))
  await screen.findByText(translate('nl', 'customise.updates.unknownWork'))
  expect(bridge.installUpdate).not.toHaveBeenCalled()
})

it('updates yt-dlp by itself, also when the clock stands still', async () => {
  vi.spyOn(Date, 'now').mockReturnValue(Date.now())
  start({ auto_download: true }, true)
  await waitFor(() => expect(posted()).toEqual([{ action: 'check' }, { action: 'update' }]))
})

it('asks PyPI at most once a day, also when the app starts more often', async () => {
  answers['/api/updates'] = { ytdlp: { ...YTDLP, checked_at: new Date().toISOString() } }
  start({ auto_download: true }, true)
  await waitFor(() => expect(posted()).toEqual([{ action: 'update' }]))
})

it.each([
  ['during an analysis', { '/api/health': { busy: true } }],
  ['after the user went back', { '/api/updates': { ytdlp: { ...YTDLP, rejected: true } } }],
  ['without a newer version', { '/api/updates': { ytdlp: { ...YTDLP, update_available: false } } }],
])('leaves yt-dlp alone %s', async (_, changed) => {
  Object.assign(answers, changed)
  start({ auto_download: true }, true)
  await waitFor(() => expect(posted()).toEqual([{ action: 'check' }]))
  await act(() => new Promise((resolve) => setTimeout(resolve, 30)))
  expect(posted()).toEqual([{ action: 'check' }])
})
