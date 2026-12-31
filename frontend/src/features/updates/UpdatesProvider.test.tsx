import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'

import * as bridge from '../../api/bridge'
import { ApiError, request } from '../../api/client'
import { translate } from '../../i18n'
import { AppUpdate } from './AppUpdate'
import { UpdateFrame } from './UpdateBar'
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
    general: { onboarding_done: true },
  }
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queries}>
      <UpdatesProvider>
        <UpdateFrame>
          <AppUpdate />
        </UpdateFrame>
      </UpdatesProvider>
    </QueryClientProvider>,
  )
  return queries
}
type Key = Parameters<typeof translate>[1]
const text = (key: Key, params?: Parameters<typeof translate>[2]) => translate('nl', key, params)
const button = (key: Key, params?: Parameters<typeof translate>[2]) =>
  screen.findByRole('button', { name: text(key, params) })
const click = async (key: Key, params?: Parameters<typeof translate>[2]) =>
  userEvent.click(await button(key, params))
const NEXT = { version: update.version }
/** A download that ends when the test says so. */
function slowDownload() {
  let end!: (error?: string) => void
  let report!: Parameters<typeof bridge.downloadUpdate>[0]
  vi.mocked(bridge.downloadUpdate).mockImplementation((onProgress) => {
    report = onProgress
    return new Promise((resolve, reject) => {
      end = (error) => (error ? reject(error) : resolve())
    })
  })
  return {
    report: (received: number, total: number | null) => act(() => report({ received, total })),
    end: (error?: string) => act(async () => end(error)),
  }
}

beforeEach(() => {
  vi.resetAllMocks()
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
  vi.mocked(bridge.cancelDownload).mockResolvedValue()
  answers = {
    '/api/health': { busy: false, work: [], version: '1.0.0' },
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
  await button('updates.button.download', NEXT)
  expect(bridge.checkForUpdate).toHaveBeenCalledExactlyOnceWith('beta')
  expect(bridge.downloadUpdate).not.toHaveBeenCalled()
})

it('does nothing by itself when that is off', async () => {
  start({ auto_check: false, auto_download: true }, true)
  await button('updates.look')
  expect(screen.queryByRole('region', { name: text('updates.region') })).toBeNull()
  await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
  expect(bridge.checkForUpdate).not.toHaveBeenCalled()
  expect(posted()).toEqual([])
})

it('downloads by itself when the user wants that, but never installs', async () => {
  start({ auto_download: true })
  await button('updates.button.install', NEXT)
  expect(bridge.downloadUpdate).toHaveBeenCalledOnce()
  expect(bridge.installUpdate).not.toHaveBeenCalled()
})

it('forgets a downloaded update when the user chooses another channel', async () => {
  const queries = start({ auto_download: true })
  await button('updates.button.install', NEXT)
  vi.mocked(bridge.checkForUpdate).mockResolvedValue(null)
  act(() => {
    queries.setQueryData<{ updates: object }>(['settings'], (old) => ({
      ...old!,
      updates: { auto_check: true, auto_download: true, channel: 'stable' },
    }))
  })
  await screen.findByText(text('updates.newest', { version: '1.0.0' }))
  expect(vi.mocked(bridge.checkForUpdate).mock.calls).toEqual([['beta'], ['stable']])
})

it('stays silent when the automatic check fails', async () => {
  vi.mocked(bridge.checkForUpdate).mockRejectedValue('check_failed')
  start({})
  await waitFor(() => expect(bridge.checkForUpdate).toHaveBeenCalledOnce())
  await click('updates.look')
  await screen.findByText(translate('nl', 'updates.error.check_failed'))
  expect(bridge.checkForUpdate).toHaveBeenCalledTimes(2)
})

it('starts the download with the first click, and goes on when the pop-up is closed', async () => {
  const download = slowDownload()
  start({})
  await click('updates.button.download', NEXT)
  const dialog = await screen.findByRole('dialog', { name: text('updates.title') })
  expect(dialog.textContent).toContain(text('updates.versions', { current: '1.0.0', next: '9.9.9' }))
  download.report(90_000_000, 200_000_000)
  expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('45')
  expect(dialog.textContent).toContain(text('updates.size', { received: '90 MB', total: '200 MB' }))

  await click('updates.close')
  expect(screen.queryByRole('dialog')).toBeNull()
  await click('updates.button.downloading', { percent: 45 })
  await screen.findByRole('dialog')
  expect(bridge.downloadUpdate).toHaveBeenCalledOnce()

  await download.end()
  await button('updates.install')
  await click('updates.later')
  expect(screen.queryByRole('dialog')).toBeNull()
  await button('updates.button.install', NEXT)
  expect(bridge.installUpdate).not.toHaveBeenCalled()
})

it('stops the download when the user cancels, whatever comes after it', async () => {
  const download = slowDownload()
  start({})
  await click('updates.button.download', NEXT)
  await click('updates.cancel')
  expect(bridge.cancelDownload).toHaveBeenCalledOnce()
  expect(screen.queryByRole('dialog')).toBeNull()
  await download.end('cancelled')
  await button('updates.button.download', NEXT)
})

it.each([
  ['offline', 'updates.error.offline'],
  ['bad_signature', 'updates.error.bad_signature'],
  ['something else', 'updates.error.download_failed'],
] as const)('explains the error %s and tries again', async (code, message) => {
  const download = slowDownload()
  start({})
  await click('updates.button.download', NEXT)
  await download.end(code)
  expect((await screen.findByRole('alert')).textContent).toBe(text(message))
  await button('updates.button.download_failed')
  await click('updates.retry')
  expect(screen.queryByRole('alert')).toBeNull()
  await download.end()
  await button('updates.install')
})

it('keeps the download when installing fails', async () => {
  vi.mocked(bridge.installUpdate).mockRejectedValueOnce('disk_full')
  start({ auto_download: true })
  await click('updates.button.install', NEXT)
  await click('updates.install')
  expect((await screen.findByRole('alert')).textContent).toBe(text('updates.error.disk_full'))
  await click('updates.retry')
  await waitFor(() => expect(bridge.installUpdate).toHaveBeenCalledTimes(2))
  expect(bridge.downloadUpdate).toHaveBeenCalledOnce()
})

it('says what is running, and installs afterwards only when the user chose that', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ['setInterval', 'clearInterval'] })
  const busy = { busy: true, work: ['analysis', 'something_new'], version: '1.0.0' }
  const ready = { busy: false, work: [], version: '1.0.0' }
  answers['/api/health'] = busy
  start({ auto_download: true })
  await click('updates.button.install', NEXT)
  await click('updates.install')
  await screen.findByText(text('updates.busy'))
  expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
    text('updates.work.analysis'),
    text('updates.work.other'),
  ])

  // Without a choice the message only goes away.
  answers['/api/health'] = ready
  await act(() => vi.advanceTimersByTimeAsync(4000))
  await waitFor(() => expect(screen.queryByText(text('updates.busy'))).toBeNull())
  expect(bridge.installUpdate).not.toHaveBeenCalled()

  answers['/api/health'] = busy
  await click('updates.install')
  await click('updates.wait')
  await click('updates.close')
  await button('updates.button.waiting')
  // No answer is no permission.
  answers['/api/health'] = new ApiError(0, 'backend_unreachable', '')
  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(bridge.installUpdate).not.toHaveBeenCalled()
  answers['/api/health'] = ready
  await act(() => vi.advanceTimersByTimeAsync(4000))
  await waitFor(() => expect(bridge.installUpdate).toHaveBeenCalledOnce())
  vi.useRealTimers()
})

it.each([
  ['an error', new ApiError(500, 'internal', '')],
  ['no answer', new ApiError(0, 'backend_unreachable', '')],
])('does not install when the backend gives %s', async (_, error) => {
  start({ auto_download: true })
  await click('updates.button.install', NEXT)
  answers['/api/health'] = error
  await click('updates.install')
  expect((await screen.findByRole('alert')).textContent).toBe(text('updates.unknownWork'))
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
  ['during an analysis', { '/api/health': { busy: true, work: ['analysis'], version: '1.0.0' } }],
  ['after the user went back', { '/api/updates': { ytdlp: { ...YTDLP, rejected: true } } }],
  ['without a newer version', { '/api/updates': { ytdlp: { ...YTDLP, update_available: false } } }],
])('leaves yt-dlp alone %s', async (_, changed) => {
  Object.assign(answers, changed)
  start({ auto_download: true }, true)
  await waitFor(() => expect(posted()).toEqual([{ action: 'check' }]))
  await act(() => new Promise((resolve) => setTimeout(resolve, 30)))
  expect(posted()).toEqual([{ action: 'check' }])
})
