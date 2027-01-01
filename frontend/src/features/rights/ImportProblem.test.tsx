import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { Job } from '../../api/projects'
import { ImportProblem, isImportProblem } from './ImportProblem'
import { PendingDialogs } from './PendingDialogs'
import { makeSource } from './testData'
import { useStartAnalysis } from './useStartAnalysis'

const settings = {
  general: { ai_notice_accepted: [] },
  providers: { gemini: { model: '', base_url: null } },
  ai_receivers: { gemini: { server: 'https://generativelanguage.googleapis.com', needs_notice: true } },
}

const source = makeSource({ type: 'youtube', video_id: 'v1', file_state: 'pending' })
const estimate = {
  duration_s: 60,
  estimated_bytes: 6e9,
  free_bytes: 9e9,
  needs_confirmation: true,
}
const calls: [string, string, unknown][] = []

type Answer = (path: string) => Response | undefined

/** The screen of a failed job. `answer` replaces the normal answer to a call. */
function setup(code: string, answer: Answer = () => undefined) {
  calls.length = 0
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    if (init.method !== 'GET') {
      calls.push([init.method!, url, init.body && JSON.parse(String(init.body))])
    }
    const given = answer(url)
    if (given) return given
    if (url.endsWith('import-estimate')) return Response.json(estimate)
    if (url === '/api/settings') return Response.json(settings)
    return Response.json(url.endsWith('/file') ? source : { id: 'j2' })
  })
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
  const onStarted = vi.fn<(job: Job) => void>()
  function Screen() {
    const flow = useStartAnalysis(onStarted, 'j1')
    return (
      <>
        <ImportProblem source={source} code={code} flow={flow} />
        <PendingDialogs flow={flow} />
      </>
    )
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Screen />
    </QueryClientProvider>,
  )
  return onStarted
}

const click = (name: string) => userEvent.click(screen.getByRole('button', { name }))
const refuse = (code: string, extra = {}) =>
  Response.json({ detail: { code, message: '', ...extra } }, { status: 409 })

afterEach(() => vi.unstubAllGlobals())

describe('ImportProblem', () => {
  it('continues the same job with a chosen file', async () => {
    vi.stubGlobal('prompt', () => '/videos/a.mp4')
    const onStarted = setup('youtube_refused')
    await click('Bestand kiezen')
    await vi.waitFor(() => expect(onStarted).toHaveBeenCalledOnce())
    expect(calls).toEqual([
      ['POST', '/api/sources/s1/file', { path: '/videos/a.mp4' }],
      ['POST', '/api/jobs/j1/retry', undefined],
    ])
  })

  it('does nothing when the user closes the dialog', async () => {
    vi.stubGlobal('prompt', () => null)
    setup('video_private')
    await click('Bestand kiezen')
    expect(calls).toEqual([])
  })

  it('asks before a download that turned out large, and starts a new job', async () => {
    const onStarted = setup('confirm_large')
    const view = screen.getByRole('button', { name: 'Grootte bekijken' })
    await vi.waitFor(() => expect(view).toHaveProperty('disabled', false))
    await userEvent.click(view)
    await click('Toch ophalen')
    await vi.waitFor(() => expect(onStarted).toHaveBeenCalledOnce())
    expect(calls).toEqual([['POST', '/api/jobs', { source_id: 's1', confirm_large: true }]])
  })

  it('shows the notice about the AI service, and then goes on without asking the rest again', async () => {
    vi.stubGlobal('prompt', () => '/videos/a.mp4')
    let accepted = false
    const onStarted = setup('youtube_refused', (path) =>
      path.endsWith('/retry') && !accepted
        ? refuse('ai_notice_required', { provider: 'gemini' })
        : undefined,
    )
    await click('Bestand kiezen')
    const notice = await screen.findByRole('dialog')
    expect(onStarted).not.toHaveBeenCalled()
    accepted = true
    await userEvent.click(notice.querySelector<HTMLElement>('.btn-primary')!)
    await vi.waitFor(() => expect(onStarted).toHaveBeenCalledOnce())
    expect(calls.map(([method, path]) => `${method} ${path}`)).toEqual([
      'POST /api/sources/s1/file',
      'POST /api/jobs/j1/retry',
      'PUT /api/settings',
      'POST /api/jobs/j1/retry',
    ])
  })

  it('is only for problems with getting the video', () => {
    expect(isImportProblem('video_drm')).toBe(true)
    expect(isImportProblem('file_mismatch')).toBe(true)
    expect(isImportProblem('no_speech')).toBe(false)
    expect(isImportProblem(null)).toBe(false)
  })
})
