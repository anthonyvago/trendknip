import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../api/client'
import type { Settings } from '../../api/settings'
import { AiNotice, needsNotice, noticeFor, type AiService } from './AiNotice'
import { findProblem } from './useAiState'

const receiver = (server: string, needs_notice: boolean) => ({ server, needs_notice })

/** `told`: the services that need no notice any more. */
const settings = (told: string[] = [], address: string | null = null) =>
  ({
    general: { ai_notice_accepted: ['https://api.anthropic.com'] },
    providers: {
      anthropic: { model: 'a', base_url: null },
      openai: { model: 'a', base_url: address },
      gemini: { model: 'a', base_url: null },
    },
    ai_receivers: {
      anthropic: receiver('https://api.anthropic.com', !told.includes('anthropic')),
      openai: receiver(address ?? 'https://api.openai.com', !told.includes('openai')),
      gemini: receiver('https://gemini.example', !told.includes('gemini')),
    },
  }) as unknown as Settings

describe('needsNotice', () => {
  it('follows the backend, and never asks without AI', () => {
    expect(needsNotice(settings(), 'quick')).toBe(false)
    expect(needsNotice(settings(['openai']), 'openai')).toBe(false)
    expect(needsNotice(settings(['openai']), 'anthropic')).toBe(true)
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

  const show = (
    onAccepted: () => void,
    answer: () => Response,
    { provider = 'gemini', address = null }: { provider?: AiService; address?: string | null } = {},
  ) => {
    const fetchMock = vi.fn(async (_url: string, options: RequestInit) =>
      options.method === 'GET' ? Response.json(settings([], address)) : answer(),
    )
    vi.stubGlobal('fetch', fetchMock)
    const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    queries.setQueryData(['settings'], settings([], address))
    render(
      <QueryClientProvider client={queries}>
        <AiNotice provider={provider} onAccepted={onAccepted} onCancel={() => undefined} />
      </QueryClientProvider>,
    )
    return fetchMock
  }

  it('stores that it was read before the analysis can start', async () => {
    const onAccepted = vi.fn()
    const fetchMock = show(onAccepted, () => Response.json(settings(['gemini'])))
    expect(onAccepted).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }))
    await waitFor(() => expect(onAccepted).toHaveBeenCalledOnce())
    const put = fetchMock.mock.calls.find(([, options]) => options.method === 'PUT')
    expect(JSON.parse(String(put?.[1].body))).toEqual({
      general: { ai_notice_accepted: ['https://api.anthropic.com', 'https://gemini.example'] },
    })
  })

  it.each<[AiService, string | null, string, boolean]>([
    ['gemini', null, 'naar Google (gemini.example).', true],
    ['openai', null, 'naar OpenAI (api.openai.com).', true],
    ['openai', 'https://openrouter.example', 'naar openrouter.example.', true],
    ['openai', 'http://nas.local:1234', 'naar nas.local:1234.', false],
  ])('names who receives the text: %s at %s', (provider, address, named, paid) => {
    show(vi.fn(), () => Response.json({}), { provider, address })
    expect(screen.getByText(new RegExp(named.replace(/[.()]/g, '\\$&')))).toBeTruthy()
    expect(screen.queryByText(/rekent kosten/) !== null).toBe(paid)
  })

  it('does not go on when storing fails', async () => {
    const onAccepted = vi.fn()
    show(onAccepted, () => Response.json({ detail: { code: 'internal' } }, { status: 500 }))
    await userEvent.click(screen.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }))
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(onAccepted).not.toHaveBeenCalled()
  })
})
