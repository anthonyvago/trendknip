import { Link } from 'react-router-dom'

import { GENERATED } from '../../api/generate'
import { isActive, useCancelJob, usePutFirst, useRetryJob, type Job, type Source } from '../../api/projects'
import { formatDateTime, formatDuration } from '../../app/format'
import { useFocusAfterChange } from '../../app/useFocusAfterChange'
import { Button, ProgressBar, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { nextStep } from './nextStep'
import { Thumbnail } from './Thumbnail'
import { canRetry } from './stopped'
import { useLineText, useWaitText } from './useWaitText'

export function ProjectRow({
  source,
  jobs,
  canGoFirst,
  onStart,
  onAgain,
  onDelete,
}: {
  source: Source
  /** Its analyses, the latest first. */
  jobs: Job[]
  /** Other videos are being worked on too, so the order matters. */
  canGoFirst: boolean
  onStart: () => void
  onAgain: () => void
  onDelete: () => void
}) {
  const { t, language } = useI18n()
  const cancel = useCancelJob()
  const first = usePutFirst()
  const retry = useRetryJob()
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
          {job ? <JobStatus job={job} problem={retry.error} /> : <p className="text-muted">{t('projects.new')}</p>}
        </div>
      </div>
      <div className="relative flex items-center justify-end gap-1 max-[44rem]:col-span-2">
        {!job && (
          <Button variant="primary" onClick={onStart}>
            {t('projects.start')}
          </Button>
        )}
        {job && canRetry(job) && (
          <Button
            busy={retry.isPending}
            onClick={() => retry.mutate(job.id)}
            aria-label={t('projects.retry.label', { title: source.title })}
          >
            {t('projects.retry')}
          </Button>
        )}
        {job?.status === 'failed' && nextStep(job.error_code).settings && (
          <Link
            to={`/projects/${job.id}`}
            className="btn btn-quiet"
            aria-label={t('projects.help.label', { title: source.title })}
          >
            {t('projects.help')}
          </Link>
        )}
        {/* A video from a prompt has no highlights to look for. */}
        {job?.status === 'done' && source.type !== 'made' && (
          <Button
            variant="quiet"
            onClick={onAgain}
            aria-label={t('projects.again.label', { title: source.title })}
          >
            {t('projects.again.short')}
          </Button>
        )}
        {job?.status === 'queued' && canGoFirst && (
          <Button
            variant="quiet"
            busy={first.isPending || job.is_first}
            onClick={() => first.mutate(job.id)}
            aria-label={t(job.is_first ? 'projects.first.is.label' : 'projects.first.label', {
              title: source.title,
            })}
          >
            {t(job.is_first ? 'projects.first.is' : 'projects.first')}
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

function JobStatus({ job, problem }: { job: Job; problem: unknown }) {
  const { t } = useI18n()
  const text = useErrorText()
  const waitText = useWaitText()
  const lineText = useLineText()

  if (isActive(job)) {
    const stage = job.current_stage
    const waiting = job.status === 'queued'
    const working = stage ? t(`projects.stage.${stage}`) : t('projects.starting')
    const line = lineText(job)
    const label = waiting ? waitText(stage, job) : working
    return (
      <div className="grid max-w-sm gap-1.5">
        <p className={waiting ? 'text-muted' : ''}>{label}</p>
        {line && <p className="text-xs text-muted">{line}</p>}
        {/* A bar that stands still at the start says nothing. */}
        {(!waiting || job.progress > 0) && <ProgressBar value={job.progress} label={label} />}
      </div>
    )
  }
  if (job.status === 'done') {
    return (
      <p className="flex flex-wrap gap-x-3">
        <span className="text-good">
          {t('projects.clips', { count: job.clip_count })}
          {job.approved_count > 0 &&
            ` · ${t('projects.approved', { count: job.approved_count })}`}
        </span>
        {job.provider === GENERATED && (
          <span className="text-muted">{t('generate.made')}</span>
        )}
        {job.framing && (
          <span className="text-muted">
            {t('projects.framing', { count: job.framing.total - job.framing.done })}
          </span>
        )}
        {job.source?.file_state === 'removed' && (
          <span className="text-muted">{t('projects.file_removed')}</span>
        )}
      </p>
    )
  }
  if (job.status === 'failed') {
    return <p className="line-clamp-3 text-bad">{text(problem ?? job)}</p>
  }
  return <p className="text-muted">{t('projects.cancelled')}</p>
}
