import { Link, useNavigate } from 'react-router-dom'

import type { FeedVideo } from '../../api/discover'
import { useVideoEstimate, useVideoProject } from '../../api/rights'
import { useSettings } from '../../api/settings'
import { formatBytes, formatDuration } from '../../app/format'
import { Button, Card, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LargeVideo } from './LargeVideo'
import { RightsForm } from './RightsForm'
import { useStartAnalysis } from './useStartAnalysis'

const IMPORT_SETTINGS = '/settings/imports'

/** What happens after the click: a download with its size, or a question for the file. */
function ImportNote({ video }: { video: FeedVideo }) {
  const { t, language } = useI18n()
  const imports = useSettings().data?.imports
  const automatic = Boolean(imports?.youtube_enabled && imports.youtube_consent_at)
  const estimate = useVideoEstimate(video.video_id, automatic).data

  if (!automatic) {
    return (
      <p className="text-xs text-muted">
        {t('rights.import_off')}{' '}
        <Link to={IMPORT_SETTINGS} className="underline hover:text-text">
          {t('rights.import_settings')}
        </Link>
      </p>
    )
  }
  // Keeps one line free, so the button does not move when the estimate arrives.
  return (
    <p className="min-h-8 text-xs text-muted">
      {estimate &&
        t('rights.estimate', {
          duration: formatDuration(estimate.duration_s),
          size: formatBytes(estimate.estimated_bytes, language),
          free: formatBytes(estimate.free_bytes, language),
        })}
    </p>
  )
}

/** From a video in the feed to a running analysis. */
export function AnalyseVideo({ video }: { video: FeedVideo }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const project = useVideoProject(video.video_id)
  const { pending, start, choose, confirm, cancel } = useStartAnalysis((job) =>
    navigate(`/projects/${job.id}`),
  )

  if (video.live_state !== 'none') {
    return (
      <Card>
        <h2 className="font-display text-lg font-semibold">{t('rights.title')}</h2>
        <p className="mt-2 text-sm text-muted">{t('rights.live')}</p>
      </Card>
    )
  }
  return (
    <Card>
      <h2 className="mb-3 font-display text-lg font-semibold">{t('rights.title')}</h2>
      {project.data && (
        <p className="mb-4 text-sm">
          {t('rights.project')}{' '}
          <Link to={`/projects/${project.data.id}`} className="font-medium underline">
            {t('rights.project.open')}
          </Link>
        </p>
      )}
      {pending?.step === 'file' ? (
        <div className="grid gap-4 text-sm">
          <p>{t('rights.file')}</p>
          <ErrorNote error={choose.error} />
          <Button
            variant="primary"
            disabled={choose.isPending}
            onClick={() => choose.mutate(pending.source)}
          >
            {t('rights.file.choose')}
          </Button>
        </div>
      ) : (
        <RightsForm
          // The choice of an earlier project arrives later than the video.
          key={project.data?.id}
          video={video}
          source={project.data?.source ?? undefined}
          onConfirmed={start}
        >
          <ImportNote video={video} />
        </RightsForm>
      )}
      {pending?.step === 'confirm' && (
        <LargeVideo
          estimate={pending.estimate}
          busy={confirm.isPending}
          error={confirm.error}
          onCancel={cancel}
          onConfirm={() => confirm.mutate(pending.source)}
        />
      )}
    </Card>
  )
}
