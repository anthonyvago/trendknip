import { Link } from 'react-router-dom'

import { isActive, useCancelJob, type Job, type Source } from '../../api/projects'
import { formatDateTime, formatDuration } from '../../app/format'
import { useFocusAfterChange } from '../../app/useFocusAfterChange'
import { Button, ProgressBar, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Thumbnail } from './Thumbnail'
import { useJobProgress } from './useJobProgress'

export function ProjectRow({
  source,
  jobs,
  onStart,
  onAgain,
  onDelete,
}: {
  source: Source
  /** Its analyses, the latest first. */
  jobs: Job[]
  onStart: () => void
  onAgain: () => void
  onDelete: () => void
}) {
  const { t, language } = useI18n()
  const cancel = useCancelJob()
  const focus = useFocusAfterChange<HTMLLIElement>()
  const job = jobs[0]

  return (
    <li
      {...focus}
      className="relative grid grid-cols-[9rem_minmax(0,1fr)_auto] items-center gap-5 rounded-tk border border-line bg-surface p-3 pr-4 max-[44rem]:grid-cols-[6rem_minmax(0,1fr)] max-[44rem]:gap-3"
    >
      <div className="relative aspect-video overflow-hidden rounded-tk bg-bg">
        <Thumbnail path={job?.thumbnail_url} />
        <span className="absolute right-1 bottom-1 rounded-tk bg-bg/85 px-1.5 text-xs tabular-nums">
          {formatDuration(source.duration_s)}
        </span>
      </div>
      <div className="min-w-0">
        <h2 className="truncate font-semibold">
          {job ? (
            // The link covers the row, the buttons lie on top of it.
            <Link to={`/projects/${job.id}`} className="after:absolute after:inset-0">
              {source.title}
            </Link>
          ) : (
            source.title
          )}
        </h2>
        <p className="mt-0.5 text-xs text-muted">
          {formatDateTime(source.created_at, language)}
          {jobs.length > 1 && `, ${t('projects.analyses.count', { count: jobs.length })}`}
        </p>
        <div className="mt-2 text-sm">
          {job ? <JobStatus job={job} /> : <p className="text-muted">{t('projects.new')}</p>}
        </div>
      </div>
      <div className="relative flex items-center justify-end gap-1 max-[44rem]:col-span-2">
        {!job && (
          <Button variant="primary" onClick={onStart}>
            {t('projects.start')}
          </Button>
        )}
        {job?.status === 'done' && (
          <Button
            variant="quiet"
            onClick={onAgain}
            aria-label={t('projects.again.label', { title: source.title })}
          >
            {t('projects.again.short')}
          </Button>
        )}
        {job && isActive(job) ? (
          <Button
            variant="quiet"
            busy={cancel.isPending || cancel.isSuccess}
            onClick={() => cancel.mutate(job.id)}
            aria-label={t('projects.cancel.label', { title: source.title })}
          >
            {t('projects.cancel')}
          </Button>
        ) : (
          <Button
            variant="quiet"
            onClick={onDelete}
            aria-label={t('projects.delete.label', { title: source.title })}
          >
            {t('projects.delete')}
          </Button>
        )}
      </div>
    </li>
  )
}

function JobStatus({ job }: { job: Job }) {
  const { t } = useI18n()
  const text = useErrorText()
  const { stage, overall } = useJobProgress(job)

  if (job.status === 'running') {
    const label = stage ? t(`projects.stage.${stage}`) : t('projects.starting')
    return (
      <div className="grid max-w-sm gap-1.5">
        <p>{label}</p>
        <ProgressBar value={overall} label={label} />
      </div>
    )
  }
  if (job.status === 'done') {
    return (
      <p className="flex flex-wrap gap-x-3">
        <span className="text-good">{t('projects.clips', { count: job.clip_count })}</span>
        {job.source?.file_state === 'removed' && (
          <span className="text-muted">{t('projects.file_removed')}</span>
        )}
      </p>
    )
  }
  if (job.status === 'failed') {
    return <p className="line-clamp-2 text-bad">{text(job.error_code)}</p>
  }
  return (
    <p className="text-muted">
      {t(job.status === 'queued' ? 'projects.queued' : 'projects.cancelled')}
    </p>
  )
}
