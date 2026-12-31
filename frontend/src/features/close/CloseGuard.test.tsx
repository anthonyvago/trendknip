import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'

import * as bridge from '../../api/bridge'
import { request } from '../../api/client'
import { setLocalWork } from '../../api/system'
import { I18nProvider, translate } from '../../i18n'
import { CloseGuard } from './CloseGuard'

vi.mock('../../api/bridge')
vi.mock('../../api/client', async (original) => ({
  ...(await original<typeof import('../../api/client')>()),
  request: vi.fn(),
}))

let close: () => void
const answers = () => vi.mocked(bridge.answerClose).mock.calls.map(([answer]) => answer)
const running = (...work: string[]) =>
  vi.mocked(request).mockResolvedValue({ busy: work.length > 0, work })
const text = (key: Parameters<typeof translate>[1]) => translate('nl', key)
const choose = (key: Parameters<typeof translate>[1]) =>
  userEvent.click(screen.getByRole('button', { name: text(key) }))

beforeEach(() => {
  vi.useRealTimers()
  vi.resetAllMocks()
  setLocalWork('import', false)
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
  vi.mocked(bridge.answerClose).mockResolvedValue()
  vi.mocked(bridge.onCloseRequested).mockImplementation((onRequest) => {
    close = onRequest
    return () => undefined
  })
  render(
    <I18nProvider language="nl">
      <CloseGuard />
    </I18nProvider>,
  )
})

it('closes at once when nothing is running', async () => {
  running()
  close()
  await vi.waitFor(() => expect(answers()).toEqual(['close']))
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('says what stops, what goes on later, and waits for a choice', async () => {
  running('analysis', 'export', 'something_new')
  act(close)
  await screen.findByRole('dialog', { name: text('close.title') })
  expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
    text('close.work.analysis'),
    text('close.work.export'),
    text('close.work.other'),
  ])
  expect(answers()).toEqual(['asking'])

  await choose('close.cancel')
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(answers()).toEqual(['asking'])

  act(close)
  await screen.findByRole('dialog')
  await choose('close.anyway')
  expect(answers()).toEqual(['asking', 'asking', 'close'])
})

it('asks for files that still wait to be copied, and finishes those too', async () => {
  running()
  setLocalWork('import', true)
  act(close)
  await screen.findByRole('dialog')
  expect(screen.getByRole('listitem').textContent).toBe(text('close.work.import'))
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ['setInterval', 'clearInterval'] })
  await choose('close.background')
  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(answers()).toEqual(['asking', 'background'])
  setLocalWork('import', false)
  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(answers()).toEqual(['asking', 'background', 'finished'])
})

it('closes anyway when the backend does not answer', async () => {
  vi.useFakeTimers()
  vi.mocked(request).mockImplementation(
    (_method, _path, _body, signal) =>
      new Promise((_, reject) => signal!.addEventListener('abort', () => reject(signal!.reason))),
  )
  close()
  await vi.advanceTimersByTimeAsync(2000)
  expect(answers()).toEqual([])
  // Before the shell gives up, after 5 seconds.
  await vi.advanceTimersByTimeAsync(1500)
  expect(answers()).toEqual(['close'])
})

it('goes on in the background and closes when the work is done', async () => {
  running('export')
  act(close)
  await screen.findByRole('dialog')
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ['setInterval', 'clearInterval'] })
  await choose('close.background')
  expect(screen.queryByRole('dialog')).toBeNull()

  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(answers()).toEqual(['asking', 'background'])
  running()
  await act(() => vi.advanceTimersByTimeAsync(4000))
  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(answers()).toEqual(['asking', 'background', 'finished'])
})

it('says so when there is no system tray', async () => {
  running('export')
  act(close)
  await screen.findByRole('dialog')
  vi.mocked(bridge.answerClose).mockRejectedValueOnce('no tray')
  await choose('close.background')
  expect((await screen.findByRole('alert')).textContent).toBe(text('close.no_tray'))
})
