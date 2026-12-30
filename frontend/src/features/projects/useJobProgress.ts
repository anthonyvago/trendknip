import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { followJob, type Job, type JobProgress } from '../../api/projects'

/** Live progress of a running job. Updates the cached jobs when it ends. */
export function useJobProgress(job: Job): Partial<JobProgress> & Pick<JobProgress, 'overall'> {
  const queries = useQueryClient()
  const [live, setLive] = useState<JobProgress | null>(null)
  const running = job.status === 'running'

  useEffect(() => {
    if (!running) return
    const stop = new AbortController()
    void followJob(
      job.id,
      ({ event, data }) => {
        if (event === 'progress') setLive(data as JobProgress)
      },
      stop.signal,
    ).then(() => {
      if (!stop.signal.aborted) void queries.invalidateQueries({ queryKey: ['jobs'] })
    })
    return () => {
      stop.abort()
      setLive(null)
    }
  }, [job.id, running, queries])

  return live ?? { stage: job.current_stage || undefined, overall: job.progress }
}
