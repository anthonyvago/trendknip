import type { Source } from '../../api/projects'
import { useSourceEstimate } from '../../api/rights'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import type { AnalysisFlow } from './useStartAnalysis'

/** Job errors that a file from the user's own computer solves. */
const FILE_SOLVES = [
  'file_required',
  'youtube_refused',
  'site_refused',
  'link_not_supported',
  'site_unreachable',
  'no_audio',
  'video_private',
  'video_members_only',
  'video_paid',
  'video_unavailable',
  'video_drm',
  'video_age_restricted',
  'video_content_warning',
  'video_is_live',
  'download_failed',
  'file_mismatch',
]

/** Whether `ImportProblem` can help with a failed job. */
export const isImportProblem = (code: string | null): code is string =>
  code === 'confirm_large' || FILE_SOLVES.includes(code ?? '')

/**
 * Shown with a job that stopped while getting the video. Tells why, and continues
 * with a file the user chooses. The rights and the video details stay.
 */
export function ImportProblem({
  source,
  code,
  flow,
}: {
  source: Source
  code: string
  /** The flow that continues the job. Its owner also shows `PendingDialogs`. */
  flow: AnalysisFlow
}) {
  const { t } = useI18n()
  const { choose, setPending } = flow
  const tooLarge = code === 'confirm_large'
  const estimate = useSourceEstimate(source.id, tooLarge).data

  return (
    <div className="grid gap-3">
      <ErrorNote error={code}>
        {tooLarge && (
          <Button
            variant="primary"
            disabled={!estimate}
            onClick={() =>
              estimate && setPending({ step: 'confirm', source, confirmLarge: true, estimate })
            }
          >
            {t('rights.large.view')}
          </Button>
        )}
        <Button
          variant={tooLarge ? 'secondary' : 'primary'}
          busy={choose.isPending}
          onClick={() => choose.mutate(source)}
        >
          {t('rights.file.choose')}
        </Button>
      </ErrorNote>
      <ErrorNote error={choose.error} />
    </div>
  )
}
