import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { RightsSource, StartedJob } from '../../api/rights'
import { ImportProblem, isImportProblem } from './ImportProblem'

const source: RightsSource = { id: 's1', video_id: 'v1', file_state: 'pending', rights: null }
const failed = (error_code: string): StartedJob => ({ id: 'j1', error_code, source })
const calls: [string, string, unknown][] = []

function setup(job: StartedJob) {
  calls.length = 0
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    calls.push([init.method!, url, init.body && JSON.parse(String(init.body))])
    return Response.json(
      url.endsWith('import-estimate')
        ? { duration_s: 60, estimated_bytes: 6e9, free_bytes: 9e9, needs_confirmation: true }
        : { ...job, error_code: null },
    )
  })
  // jsdom has no modal dialogs.
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true
  }
  HTMLDialogElement.prototype.close = function () {
    this.open = false
  }
  const onContinued = vi.fn()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ImportProblem source={source} job={job} onContinued={onContinued} />
    </QueryClientProvider>,
  )
  return onContinued
}

afterEach(() => vi.unstubAllGlobals())

describe('ImportProblem', () => {
  it('continues the same job with a chosen file', async () => {
    vi.stubGlobal('prompt', () => '/videos/a.mp4')
    const onContinued = setup(failed('youtube_refused'))
    await userEvent.click(screen.getByRole('button', { name: 'Bestand kiezen' }))
    await vi.waitFor(() => expect(onContinued).toHaveBeenCalledOnce())
    expect(calls).toEqual([
      ['POST', '/api/sources/s1/file', { path: '/videos/a.mp4' }],
      ['POST', '/api/jobs/j1/retry', undefined],
    ])
  })

  it('does nothing when the user closes the dialog', async () => {
    vi.stubGlobal('prompt', () => null)
    setup(failed('video_private'))
    await userEvent.click(screen.getByRole('button', { name: 'Bestand kiezen' }))
    expect(calls).toEqual([])
  })

  it('asks before a download that turned out large', async () => {
    const onContinued = setup(failed('confirm_large'))
    const view = screen.getByRole('button', { name: 'Grootte bekijken' })
    await vi.waitFor(() => expect(view).toHaveProperty('disabled', false))
    await userEvent.click(view)
    await userEvent.click(screen.getByRole('button', { name: 'Toch ophalen' }))
    await vi.waitFor(() => expect(onContinued).toHaveBeenCalledOnce())
    expect(calls.at(-1)).toEqual(['POST', '/api/jobs', { source_id: 's1', confirm_large: true }])
  })

  it('is only for problems with getting the video', () => {
    expect(isImportProblem('video_drm')).toBe(true)
    expect(isImportProblem('no_speech')).toBe(false)
    expect(isImportProblem(null)).toBe(false)
  })
})
