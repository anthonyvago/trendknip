import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'

import { ApiError } from '../../api/client'
import { retryJob, startJob, useRefreshProjects, type Job, type Source } from '../../api/projects'
import type { ImportEstimate } from '../../api/rights'
import { noticeFor, type AiService } from '../settings/AiNotice'
import { useChooseFile } from './useChooseFile'

interface Start {
  source: Source
  confirmLarge: boolean
}

/** Something the user has to do before the analysis can start. */
export type Pending = Start &
  (
    | { step: 'file' }
    | { step: 'confirm'; estimate: ImportEstimate }
    | { step: 'notice'; provider: AiService }
  )

/** What the backend still needs, or null when the error is a real one. */
function missing(error: unknown, start: Start): Pending | null {
  const provider = noticeFor(error)
  if (provider) return { ...start, step: 'notice', provider }
  if (!(error instanceof ApiError)) return null
  if (error.code === 'file_required') return { ...start, step: 'file' }
  if (error.code !== 'confirm_large') return null
  return { ...start, step: 'confirm', estimate: error.data as unknown as ImportEstimate }
}

/**
 * Start an analysis, or continue the job `jobId`, and ask for what is missing on the
 * way: the video file, a confirmation for a large download, or the notice about the
 * AI service. `PendingDialogs` shows the last two.
 */
export function useStartAnalysis(
  onStarted: (job: Job) => void,
  jobId?: string,
  /** The screen says which file is meant (`FileStep`), so the user opens the file window. */
  explainsFile = false,
  /** Makes the project free for a file, such as stopping a download that still waits. */
  beforeFile?: () => Promise<unknown>,
  /** Choose moments without AI, for this analysis only. */
  withoutAi = false,
) {
  const refresh = useRefreshProjects()
  const chooseFile = useChooseFile()
  const [pending, setPending] = useState<Pending | null>(null)

  const start = async (source: Source, confirmLarge = false): Promise<void> => {
    let job: Job
    try {
      // A confirmed download is always a new job: only starting one can confirm it.
      job = await (jobId && !confirmLarge ? retryJob(jobId) : startJob(source.id, confirmLarge, withoutAi))
    } catch (error) {
      const next = missing(error, { source, confirmLarge })
      if (!next) throw error
      setPending(next)
      // Without an address the video was a file from the start, so there is nothing to explain.
      if (next.step === 'file' && !(explainsFile && source.url)) choose.mutate(source)
      return
    }
    setPending(null)
    await refresh()
    onStarted(job)
  }

  const choose = useMutation({
    mutationFn: async (source: Source) => {
      const complete = await chooseFile(source, beforeFile)
      if (!complete) return
      await refresh()
      await start(complete)
    },
  })
  const resume = useMutation({
    mutationFn: ({ source, confirmLarge }: Start) => start(source, confirmLarge),
  })

  return { pending, setPending, start, choose, resume }
}

export type AnalysisFlow = ReturnType<typeof useStartAnalysis>
