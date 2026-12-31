import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { followJob, isActive, type Job, type JobProgress } from '../../api/projects'

interface Live extends Partial<JobProgress> {
  overall: number
  /** It waits for its turn to do this step. */
  waiting: boolean
}

const ofJob = (job: Job): Live => ({
  stage: job.current_stage || undefined,
  overall: job.progress,
  waiting: job.status === 'queued',
})

/** Live progress of one job, for the screen of that job. Updates the cached jobs when it ends. */
export function useJobProgress(job: Job): Live {
  const queries = useQueryClient()
  const [live, setLive] = useState<Live | null>(null)
  const active = isActive(job)

  useEffect(() => {
    if (!active) return
    const stop = new AbortController()
    void followJob(
      job.id,
      ({ event, data }) => {
        if (event === 'snapshot') setLive(ofJob(data as Job))
        if (event === 'progress') setLive({ ...(data as JobProgress), waiting: false })
        if (event === 'waiting') {
          const { stage } = data as Pick<JobProgress, 'stage'>
          setLive((known) => ({ stage, overall: known?.overall ?? 0, waiting: true }))
        }
      },
      stop.signal,
    ).then(() => {
      if (!stop.signal.aborted) void queries.invalidateQueries({ queryKey: ['jobs'] })
    })
    return () => {
      stop.abort()
      setLive(null)
    }
  }, [job.id, active, queries])

  return live ?? ofJob(job)
}
