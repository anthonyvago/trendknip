import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../api/client'
import type { Settings } from '../../api/settings'
import { AiNotice, needsNotice, noticeFor } from './AiNotice'
import { findProblem } from './useAiState'

const receiver = (server: string, needs_notice: boolean) => ({ server, needs_notice })

/** `told`: the services that need no notice any more. */
const settings = (told: string[] = [], address = 'http://192.168.1.20:11434') =>
  ({
    general: { ai_notice_accepted: ['https://elders.example'] },
    providers: {
      ollama: { model: 'a', base_url: address },
    },
    ai_receivers: {
      ollama: receiver(address, !told.includes('ollama')),
    },
  }) as unknown as Settings

describe('needsNotice', () => {
  it('follows the backend, and never asks without AI', () => {
    expect(needsNotice(settings(), 'quick')).toBe(false)
    expect(needsNotice(settings(['ollama']), 'ollama')).toBe(false)
    expect(needsNotice(settings(), 'ollama')).toBe(true)
  })

  it('recognises the answer of the backend', () => {
    const refused = new ApiError(409, 'ai_notice_required', '', { provider: 'ollama' })
    expect(noticeFor(refused)).toBe('ollama')
    expect(noticeFor(new ApiError(409, 'busy', ''))).toBeNull()
    expect(noticeFor(null)).toBeNull()
  })
})

describe('findProblem', () => {
  const provider = (detail_code: string, ids: string[] = []) =>
    ({ detail_code, models: ids.map((id) => ({ id, name: id })) }) as never
  const known = settings(['ollama'])

  it('says what keeps the chosen AI from working', () => {
    expect(findProblem(settings(), 'ollama', 'a', provider('ok', ['a']))).toBe('notice')
    expect(findProblem(known, 'ollama', 'a', provider('unreachable'))).toBe('unreachable')
    expect(findProblem(known, 'ollama', '', provider('ok', ['a']))).toBe('no_model')
    expect(findProblem(known, 'ollama', 'gone', provider('ok', ['a']))).toBe('model_gone')
    expect(findProblem(known, 'ollama', 'a', provider('ok', ['a']))).toBeNull()
    // The list is still on its way.
    expect(findProblem(known, 'ollama', 'a', undefined)).toBeNull()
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
    address = 'https://ollama.example',
  ) => {
    const fetchMock = vi.fn(async (_url: string, options: RequestInit) =>
      options.method === 'GET' ? Response.json(settings([], address)) : answer(),
    )
    vi.stubGlobal('fetch', fetchMock)
    const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    queries.setQueryData(['settings'], settings([], address))
    render(
      <QueryClientProvider client={queries}>
        <AiNotice provider="ollama" onAccepted={onAccepted} onCancel={() => undefined} />
      </QueryClientProvider>,
    )
    return fetchMock
  }

  it('stores that it was read before the analysis can start', async () => {
    const onAccepted = vi.fn()
    const fetchMock = show(onAccepted, () => Response.json(settings(['ollama'])))
    expect(onAccepted).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }))
    await waitFor(() => expect(onAccepted).toHaveBeenCalledOnce())
    const put = fetchMock.mock.calls.find(([, options]) => options.method === 'PUT')
    expect(JSON.parse(String(put?.[1].body))).toEqual({
      general: { ai_notice_accepted: ['https://elders.example', 'https://ollama.example'] },
    })
  })

  it.each([
    ['https://ollama.example', 'naar ollama.example.'],
    ['http://nas.local:1234', 'naar nas.local:1234.'],
  ])('names who receives the text: %s', (address, named) => {
    show(vi.fn(), () => Response.json({}), address)
    expect(screen.getByText(new RegExp(named.replaceAll('.', '\\.')))).toBeTruthy()
  })

  it('does not go on when storing fails', async () => {
    const onAccepted = vi.fn()
    show(onAccepted, () => Response.json({ detail: { code: 'internal' } }, { status: 500 }))
    await userEvent.click(screen.getByRole('button', { name: 'Begrepen, deze AI gebruiken' }))
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(onAccepted).not.toHaveBeenCalled()
  })
})
