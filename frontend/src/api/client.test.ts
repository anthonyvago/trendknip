import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, connect, parseEvents, request } from './client'

afterEach(() => vi.unstubAllGlobals())

describe('parseEvents', () => {
  it('keeps an unfinished event for the next chunk', () => {
    const first = parseEvents('event: progress\r\ndata: {"overall":0.5}\r\n\r\nevent: do')
    expect(first.events).toEqual([{ event: 'progress', data: { overall: 0.5 } }])
    const second = parseEvents(first.rest + 'ne\ndata: {}\n\n')
    expect(second.events).toEqual([{ event: 'done', data: {} }])
    expect(second.rest).toBe('')
  })

  it('skips keep-alive comments', () => {
    expect(parseEvents(': ping\n\n').events).toEqual([])
  })
})

describe('request', () => {
  it('sends the token and returns JSON', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => Response.json({ ok: 1 }))
    vi.stubGlobal('fetch', fetchMock)
    connect('http://127.0.0.1:1', 'secret')
    await expect(request('GET', '/api/health')).resolves.toEqual({ ok: 1 })
    expect(fetchMock.mock.calls[0]?.[1]?.headers).toMatchObject({ 'X-TrendKnip-Token': 'secret' })
  })

  it('turns an error body into a code', async () => {
    vi.stubGlobal('fetch', async () =>
      Response.json({ detail: { code: 'rights_required', message: 'x', extra: 1 } }, { status: 409 }),
    )
    const error = await request('POST', '/api/jobs', {}).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, code: 'rights_required', data: { extra: 1 } })
  })

  it('reports an unreachable backend', async () => {
    vi.stubGlobal('fetch', async () => {
      throw new TypeError('refused')
    })
    await expect(request('GET', '/x')).rejects.toMatchObject({ code: 'backend_unreachable' })
  })
})
