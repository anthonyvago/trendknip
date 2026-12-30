import { Link } from 'react-router-dom'

import { mediaUrl } from '../../api/client'
import {
  isActive,
  useCancelJob,
  useRetryJob,
  type Job,
  type JobStatus,
  type Stage,
} from '../../api/projects'
import { Button, ErrorNote, PageHeader, ProgressBar } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { AiNotice, noticeFor } from '../settings/AiNotice'
import { nextStep } from './nextStep'
import { useJobProgress } from './useJobProgress'

const STAGES: Stage[] = ['prepare', 'transcribe', 'highlights', 'reframe', 'captions']

const INTRO: Record<Exclude<JobStatus, 'done'>, MessageKey> = {
  queued: 'projects.queued.help',
  running: 'projects.running.help',
  failed: 'projects.failed.help',
  cancelled: 'projects.cancelled.help',
}

/** Shown until the clips are ready: what is happening, or what went wrong. */
export function Progress({ job }: { job: Job }) {
  const { t } = useI18n()
  const cancel = useCancelJob()
  const retry = useRetryJob()
  // A retry can use other settings than the first attempt, so it can need the notice too.
  const notice = noticeFor(retry.error)
  const progress = useJobProgress(job)
  const stages: Stage[] = job.source?.type === 'youtube' ? ['download', ...STAGES] : STAGES
  const current = progress.stage ? stages.indexOf(progress.stage) : 0
  const step = nextStep(job.error_code)

  return (
    <div className="mx-auto grid max-w-2xl gap-6 p-8">
      <Link to="/projects" className="justify-self-start text-sm text-muted hover:text-text">
        ← {t('nav.projects')}
      </Link>
      <PageHeader
        title={job.source?.title ?? ''}
        intro={job.status === 'done' ? undefined : t(INTRO[job.status])}
      />
      {job.status === 'failed' && (
        <ErrorNote error={job.error_code ?? 'internal'}>
          {step.settings && (
            <Link to={`/settings/${step.settings}`} className="btn btn-secondary">
              {t('projects.settings')}
            </Link>
          )}
          {step.otherFile && (
            <Link to="/projects" className="btn btn-secondary">
              {t('projects.other')}
            </Link>
          )}
        </ErrorNote>
      )}
      <div className="grid items-start gap-6 rounded-tk border border-line bg-surface p-5 sm:grid-cols-[14rem_minmax(0,1fr)]">
        <div className="aspect-video overflow-hidden rounded-tk bg-bg">
          {job.thumbnail_url && (
            <img src={mediaUrl(job.thumbnail_url)} alt="" className="size-full object-cover" />
          )}
        </div>
        <ol className="grid gap-1" aria-label={t('projects.stages')}>
          {[...stages, 'ready' as const].map((stage, index) => (
            <StageRow
              key={stage}
              label={t(`projects.stage.${stage}`)}
              note={
                index === current && progress.detail === 'model_download'
                  ? t('projects.stage.model')
                  : undefined
              }
              state={index < current ? 'done' : index === current ? 'current' : 'waiting'}
              running={job.status === 'running'}
              progress={progress.stage_progress ?? null}
            />
          ))}
        </ol>
      </div>
      <ErrorNote error={cancel.error ?? (notice ? null : retry.error)} />
      <div>
        {isActive(job) ? (
          // Stopping can take a moment: the job runs on until it notices.
          <Button disabled={cancel.isPending || cancel.isSuccess} onClick={() => cancel.mutate(job.id)}>
            {t('projects.cancel')}
          </Button>
        ) : (
          job.error_code !== 'media_missing' && (
            <Button
              variant="primary"
              disabled={retry.isPending}
              onClick={() => {
                cancel.reset()
                retry.mutate(job.id)
              }}
            >
              {t(job.status === 'failed' ? 'projects.retry' : 'projects.resume')}
            </Button>
          )
        )}
      </div>
      {notice && (
        <AiNotice
          provider={notice}
          onCancel={retry.reset}
          onAccepted={() => retry.mutate(job.id)}
        />
      )}
    </div>
  )
}

function StageRow({
  label,
  note,
  state,
  running,
  progress,
}: {
  label: string
  note: string | undefined
  state: 'done' | 'current' | 'waiting'
  running: boolean
  progress: number | null
}) {
  const { t } = useI18n()
  return (
    <li
      aria-current={state === 'current' ? 'step' : undefined}
      className={`grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-2 py-1 text-sm ${
        state === 'waiting' ? 'text-muted' : ''
      }`}
    >
      <span aria-hidden="true" className={state === 'done' ? 'text-good' : 'text-muted'}>
        {state === 'done' ? '✓' : state === 'current' ? '●' : '○'}
      </span>
      <span className={state === 'current' ? 'font-semibold' : ''}>
        {label}
        {state === 'done' && <span className="sr-only">, {t('projects.stage.done')}</span>}
      </span>
      {state === 'current' && running && (
        <div className="col-start-2 grid gap-1.5 py-1.5">
          <ProgressBar value={progress} label={label} />
          {note && <p className="text-xs text-muted">{note}</p>}
        </div>
      )}
    </li>
  )
}
