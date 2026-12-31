import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import type { StreamEvent } from './client'
import { followJob } from './projects'

beforeEach(() => void vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const stream = (...events: [string, unknown][]) =>
  new Response(
    events.map(([event, data]) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`).join(''),
  )

it('connects again after a lost connection and stops at the end', async () => {
  const running: [string, unknown] = ['snapshot', { status: 'running' }]
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(stream(running, ['progress', { overall: 0.2 }]))
    .mockRejectedValueOnce(new TypeError('offline'))
    .mockResolvedValueOnce(stream(running, ['done', {}]))
  vi.stubGlobal('fetch', fetch)

  const events: StreamEvent[] = []
  const following = followJob('job', (event) => events.push(event), new AbortController().signal)
  await vi.advanceTimersByTimeAsync(20_000)
  await following
  expect(events.map(({ event }) => event)).toEqual(['snapshot', 'progress', 'snapshot', 'done'])
})

it('stops when the job no longer exists', async () => {
  const body = JSON.stringify({ detail: { code: 'not_found', message: '' } })
  const fetch = vi.fn().mockResolvedValue(new Response(body, { status: 404 }))
  vi.stubGlobal('fetch', fetch)
  await followJob('job', () => {}, new AbortController().signal)
  expect(fetch).toHaveBeenCalledTimes(1)
})

it('stops when asked to', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
  const stop = new AbortController()
  const following = followJob('job', () => {}, stop.signal)
  await vi.advanceTimersByTimeAsync(100)
  stop.abort()
  await following
})
