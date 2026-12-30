import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { pickFile } from '../../api/bridge'
import { ApiError } from '../../api/client'
import {
  attachFile,
  startJob,
  type ImportEstimate,
  type RightsSource,
  type StartedJob,
} from '../../api/rights'
import { useI18n } from '../../i18n'

const EXTENSIONS = ['mp4', 'mov', 'mkv', 'webm', 'm4v', 'mp3', 'wav', 'm4a']

/** Let the user choose the file of a source. Returns null when they close the dialog. */
export function useChooseFile() {
  const { t } = useI18n()
  return async (source: RightsSource): Promise<RightsSource | null> => {
    const path = await pickFile([{ name: t('rights.file_type'), extensions: EXTENSIONS }])
    return path ? attachFile(source.id, path) : null
  }
}

/** Something the user has to do before the analysis can start. */
export type Pending =
  | { step: 'file'; source: RightsSource }
  | { step: 'confirm'; source: RightsSource; estimate: ImportEstimate }

/**
 * Start the analysis of a source, and ask for what is missing on the way:
 * the video file, or a confirmation for a large download.
 */
export function useStartAnalysis(onStarted: (job: StartedJob) => void) {
  const queries = useQueryClient()
  const chooseFile = useChooseFile()
  const [pending, setPending] = useState<Pending | null>(null)

  const start = async (source: RightsSource, confirmLarge = false): Promise<void> => {
    let job: StartedJob
    try {
      job = await startJob(source.id, confirmLarge)
    } catch (error) {
      const code = error instanceof ApiError ? error.code : ''
      if (code === 'file_required') {
        setPending({ step: 'file', source })
        return choose.mutate(source)
      }
      if (code === 'confirm_large') {
        const estimate = (error as ApiError).data as unknown as ImportEstimate
        return setPending({ step: 'confirm', source, estimate })
      }
      throw error
    }
    void queries.invalidateQueries({ queryKey: ['jobs'] })
    void queries.invalidateQueries({ queryKey: ['sources'] })
    onStarted(job)
  }

  const choose = useMutation({
    mutationFn: async (source: RightsSource) => {
      const complete = await chooseFile(source)
      if (complete) await start(complete)
    },
  })
  const confirm = useMutation({ mutationFn: (source: RightsSource) => start(source, true) })

  return { pending, start, choose, confirm, cancel: () => setPending(null) }
}
