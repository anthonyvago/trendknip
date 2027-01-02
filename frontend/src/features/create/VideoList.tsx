import { Link } from 'react-router-dom'

import {
  isMaking,
  useCancelGeneration,
  useRemoveGeneration,
  useRetryGeneration,
  type Generation,
} from '../../api/generate'
import { useFocusAfterChange } from '../../app/useFocusAfterChange'
import { Button, ErrorNote, ProgressBar, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Thumbnail } from '../projects/Thumbnail'
import { useProgressText } from './progress'

/** Videos that are being made, and those that were. */
export function VideoList({
  videos,
  styleName,
  onReuse,
}: {
  videos: Generation[]
  /** Null for a style that was deleted. */
  styleName: (id: string) => string | null
  onReuse: (video: Generation) => void
}) {
  const { t } = useI18n()
  if (!videos.length) return <p className="text-sm text-muted">{t('create.list.empty')}</p>
  return (
    <>
      {videos.some(isMaking) && (
        <p className="text-sm text-muted">{t('create.list.closing')}</p>
      )}
      <ul className="grid gap-3" aria-label={t('create.list')}>
        {videos.map((video) => (
          <VideoRow
            key={video.id}
            video={video}
            style={styleName(video.style_id)}
            onReuse={() => onReuse(video)}
          />
        ))}
      </ul>
    </>
  )
}

function VideoRow({
  video,
  style,
  onReuse,
}: {
  video: Generation
  style: string | null
  onReuse: () => void
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const cancel = useCancelGeneration()
  const retry = useRetryGeneration()
  const remove = useRemoveGeneration()
  const progress = useProgressText(video, 'video')
  const focus = useFocusAfterChange<HTMLLIElement>()
  const making = isMaking(video)
  const stopped = video.status === 'failed' || video.status === 'cancelled'
  const title = video.prompt

  return (
    <li
      {...focus}
      className="grid grid-cols-[4.5rem_minmax(0,1fr)_auto] items-center gap-4 rounded-tk border border-line bg-surface p-3 max-[44rem]:grid-cols-[4.5rem_minmax(0,1fr)]"
    >
      <div className="aspect-square overflow-hidden rounded-tk bg-bg">
        <Thumbnail path={video.thumbnail_url} />
      </div>
      <div className="grid min-w-0 gap-1 text-sm">
        <p className="line-clamp-2 font-medium break-words">{title}</p>
        <p className="text-xs text-muted">
          {[
            style,
            video.ratio,
            t('create.video.seconds.value', { count: video.seconds }),
            t(`create.video.quality.${video.quality}`),
          ]
            .filter(Boolean)
            .join(' · ')}
        </p>
        {making && (
          <div role="status" className="grid max-w-sm gap-1.5">
            <p>{progress}</p>
            {video.stage && <ProgressBar value={null} label={progress} />}
          </div>
        )}
        {video.status === 'done' && <p className="text-good">{t('create.ready')}</p>}
        {video.status === 'cancelled' && <p className="text-muted">{t('create.cancelled')}</p>}
        {video.status === 'failed' && <p className="text-bad">{errorText(video.error_code)}</p>}
        <ErrorNote error={cancel.error ?? retry.error ?? remove.error} />
      </div>
      <div className="flex flex-wrap items-center justify-end gap-1 max-[44rem]:col-span-2">
        {video.job_id && (
          <Link
            to={`/projects/${video.job_id}`}
            className="btn btn-primary"
            aria-label={t('create.open.label', { title })}
          >
            {t('create.open')}
          </Link>
        )}
        {stopped && (
          <Button
            busy={retry.isPending}
            onClick={() => retry.mutate(video.id)}
            aria-label={t('create.retry.label', { title })}
          >
            {t('create.retry')}
          </Button>
        )}
        {!making && (
          <Button
            variant="quiet"
            onClick={onReuse}
            aria-label={t('create.reuse.label', { title })}
          >
            {t('create.reuse')}
          </Button>
        )}
        {making && (
          <Button
            variant="quiet"
            busy={cancel.isPending || cancel.isSuccess}
            onClick={() => cancel.mutate(video.id)}
            aria-label={t('create.cancel.label', { title })}
          >
            {t('create.cancel')}
          </Button>
        )}
        {stopped && (
          <Button
            variant="quiet"
            busy={remove.isPending}
            onClick={() => remove.mutate(video.id)}
            aria-label={t('create.remove.label', { title })}
          >
            {t('create.remove')}
          </Button>
        )}
      </div>
    </li>
  )
}
