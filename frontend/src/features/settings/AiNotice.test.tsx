import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../api/client'
import type { ProviderName, Settings } from '../../api/settings'
import { AiNotice, needsNotice, noticeFor } from './AiNotice'
import { findProblem } from './useAiState'

const settings = (accepted: string[] = [], address: string | null = null) =>
  ({
    general: { ai_notice_accepted: accepted },
    providers: {
      anthropic: { model: 'a', base_url: null },
      openai: { model: 'a', base_url: address },
      ollama: { model: 'a', base_url: address },
    },
  }) as unknown as Settings

describe('needsNotice', () => {
  it.each<[ProviderName, string[], string | null, boolean]>([
    ['quick', [], null, false],
    ['anthropic', [], null, true],
    ['anthropic', ['anthropic'], null, false],
    ['anthropic', ['openai'], null, true],
    ['openai', [], null, true],
    ['openai', [], 'http://localhost:1234/v1', false],
    ['ollama', [], null, false],
    ['ollama', [], 'http://192.168.1.5:11434', false],
    ['ollama', [], 'https://ollama.example.com', true],
  ])('%s, accepted %j, address %s: %s', (name, accepted, address, needed) => {
    expect(needsNotice(settings(accepted, address), name)).toBe(needed)
  })

  it('recognises the answer of the backend', () => {
    const refused = new ApiError(409, 'ai_notice_required', '', { provider: 'gemini' })
    expect(noticeFor(refused)).toBe('gemini')
    expect(noticeFor(new ApiError(409, 'busy', ''))).toBeNull()
    expect(noticeFor(null)).toBeNull()
  })
})

describe('findProblem', () => {
  const provider = (detail_code: string, ids: string[] = []) =>
    ({ detail_code, models: ids.map((id) => ({ id, name: id })) }) as never
  const known = settings(['anthropic'])

  it('says what keeps the chosen AI from working', () => {
    expect(findProblem(settings(), 'anthropic', 'a', provider('ok', ['a']))).toBe('notice')
    expect(findProblem(known, 'anthropic', 'a', provider('bad_key'))).toBe('bad_key')
    expect(findProblem(known, 'anthropic', '', provider('ok', ['a']))).toBe('no_model')
    expect(findProblem(known, 'anthropic', 'gone', provider('ok', ['a']))).toBe('model_gone')
    expect(findProblem(known, 'anthropic', 'a', provider('ok', ['a']))).toBeNull()
    // The list is still on its way.
    expect(findProblem(known, 'anthropic', 'a', undefined)).toBeNull()
  })
})

describe('AiNotice', () => {
  beforeAll(() => {
    // jsdom has no modal dialogs.
    HTMLDialogElement.prototype.showModal = function () {
      this.open = true
    }
    HTMLDialogElement.prototype.close = function () {
      this.open = false
    }
  })
  afterEach(() => vi.unstubAllGlobals())

  const show = (onAccepted: () => void, answer: () => Response) => {
    const fetchMock = vi.fn(async (_url: string, options: RequestInit) =>
      options.method === 'GET' ? Response.json(settings(['openai'])) : answer(),
    )
    vi.stubGlobal('fetch', fetchMock)
    const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    queries.setQueryData(['settings'], settings(['openai']))
    render(
      <QueryClientProvider client={queries}>
        <AiNotice provider="gemini" onAccepted={onAccepted} onCancel={() => undefined} />
      </QueryClientProvider>,
    )
    return fetchMock
  }

  it('stores that it was read before the analysis can start', async () => {
    const onAccepted = vi.fn()
    const fetchMock = show(onAccepted, () => Response.json(settings(['openai', 'gemini'])))
    expect(onAccepted).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }))
    await waitFor(() => expect(onAccepted).toHaveBeenCalledOnce())
    const put = fetchMock.mock.calls.find(([, options]) => options.method === 'PUT')
    expect(JSON.parse(String(put?.[1].body))).toEqual({
      general: { ai_notice_accepted: ['openai', 'gemini'] },
    })
  })

  it('does not go on when storing fails', async () => {
    const onAccepted = vi.fn()
    show(onAccepted, () => Response.json({ detail: { code: 'internal' } }, { status: 500 }))
    await userEvent.click(screen.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }))
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(onAccepted).not.toHaveBeenCalled()
  })
})
