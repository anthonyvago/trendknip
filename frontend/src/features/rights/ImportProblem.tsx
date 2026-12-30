import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'

import {
  retryJob,
  startJob,
  useSourceEstimate,
  type RightsSource,
  type StartedJob,
} from '../../api/rights'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LargeVideo } from './LargeVideo'
import { useChooseFile } from './useStartAnalysis'

/** Job errors that a file from the user's own computer solves. */
const FILE_SOLVES = [
  'file_required',
  'youtube_refused',
  'video_private',
  'video_members_only',
  'video_unavailable',
  'video_drm',
  'video_age_restricted',
  'video_is_live',
  'download_failed',
]

/** Whether `ImportProblem` can help with a failed job. */
export const isImportProblem = (code: string | null): code is string =>
  code === 'confirm_large' || FILE_SOLVES.includes(code ?? '')

/**
 * Shown with a job that failed while getting the video. Tells why, and continues
 * the same job with a file the user chooses. The rights and the video details stay.
 */
export function ImportProblem({
  source,
  job,
  onContinued,
}: {
  source: RightsSource
  job: StartedJob
  onContinued: (job: StartedJob) => void
}) {
  const { t } = useI18n()
  const chooseFile = useChooseFile()
  const [asking, setAsking] = useState(false)
  const tooLarge = job.error_code === 'confirm_large'
  const estimate = useSourceEstimate(source.id, tooLarge).data

  const choose = useMutation({
    mutationFn: async () => {
      if (await chooseFile(source)) onContinued(await retryJob(job.id))
    },
  })
  const download = useMutation({
    mutationFn: () => startJob(source.id, true),
    onSuccess: onContinued,
  })

  return (
    <div className="grid gap-3">
      <ErrorNote error={job.error_code}>
        {tooLarge && (
          <Button variant="primary" disabled={!estimate} onClick={() => setAsking(true)}>
            {t('rights.large.view')}
          </Button>
        )}
        <Button
          variant={tooLarge ? 'secondary' : 'primary'}
          disabled={choose.isPending}
          onClick={() => choose.mutate()}
        >
          {t('rights.file.choose')}
        </Button>
      </ErrorNote>
      <ErrorNote error={choose.error} />
      {asking && estimate && (
        <LargeVideo
          estimate={estimate}
          busy={download.isPending}
          error={download.error}
          onConfirm={() => download.mutate()}
          onCancel={() => setAsking(false)}
        />
      )}
    </div>
  )
}
