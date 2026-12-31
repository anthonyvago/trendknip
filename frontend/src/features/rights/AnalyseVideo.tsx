import { Link, useNavigate } from 'react-router-dom'

import type { VideoDetails } from '../../api/discover'
import { useVideoEstimate, useVideoProject } from '../../api/rights'
import { useSettings } from '../../api/settings'
import { formatBytes, formatDuration } from '../../app/format'
import { Card } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { AnalysisSteps } from './AnalysisSteps'
import { fromFeed } from './newVideo'

const IMPORT_SETTINGS = '/settings/imports'

/** What happens after the click: a download with its size, or a question for the file. */
function ImportNote({ video }: { video: VideoDetails }) {
  const { t, language } = useI18n()
  const imports = useSettings().data?.imports
  const automatic = Boolean(imports?.youtube_enabled && imports.youtube_consent_at)
  const estimate = useVideoEstimate(video.video_id, automatic).data
  const returnState = useReturnState()

  if (!automatic) {
    return (
      <p className="text-xs text-muted">
        {t('rights.import_off')}{' '}
        <Link to={IMPORT_SETTINGS} state={returnState} className="underline hover:text-text">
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
          duration: formatDuration(estimate.duration_s ?? video.duration_s),
          size: formatBytes(estimate.estimated_bytes ?? 0, language),
          free: formatBytes(estimate.free_bytes, language),
        })}
    </p>
  )
}

/** From a video in the feed to a running analysis. */
export function AnalyseVideo({ video }: { video: VideoDetails }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const project = useVideoProject(video.video_id)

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
      <AnalysisSteps
        // The choice of an earlier project arrives later than the video.
        key={project.data?.id}
        video={fromFeed(video)}
        source={project.data?.source ?? undefined}
        onStarted={(job) => void navigate(`/projects/${job.id}`)}
      >
        <ImportNote video={video} />
      </AnalysisSteps>
    </Card>
  )
}
