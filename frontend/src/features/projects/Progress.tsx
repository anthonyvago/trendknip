import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { ApiError } from '../../api/client'
import {
  isActive,
  useCancelJob,
  type Job,
  type JobStatus,
  type Source,
  type Stage,
} from '../../api/projects'
import { useUpdateSettings } from '../../api/settings'
import { useFocusAfterChange } from '../../app/useFocusAfterChange'
import { Button, Dialog, ErrorNote, PageHeader, ProgressBar } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { NoMoment } from '../editor/NoMoment'
import { ImportProblem, isImportProblem } from '../rights/ImportProblem'
import { PendingDialogs } from '../rights/PendingDialogs'
import { RightsForm } from '../rights/RightsForm'
import { useStartAnalysis, type AnalysisFlow } from '../rights/useStartAnalysis'
import { useReturnState } from '../settings/returnTo'
import { Analyses } from './Analyses'
import { Credit } from './Credit'
import { nextStep } from './nextStep'
import { Thumbnail } from './Thumbnail'
import { useJobProgress } from './useJobProgress'
import { ADD_VIDEO } from './useAddVideos'
import { useStepText } from './useStepText'
import { useLineText, useWaitText } from './useWaitText'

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
  const navigate = useNavigate()
  const cancel = useCancelJob()
  // The same job goes on, unless a large download is confirmed: that is a new one.
  const flow = useStartAnalysis(
    (next) => {
      cancel.reset()
      void navigate(`/projects/${next.id}`)
    },
    job.id,
    false,
    // A download that waits after a refusal gives way to the file.
    async () => isActive(job) && (await cancel.mutateAsync(job.id)),
  )
  // Cancelling makes place for continuing, and the other way around.
  const focus = useFocusAfterChange<HTMLDivElement>('.btn')
  const progress = useJobProgress(job)
  const waitText = useWaitText()
  const lineText = useLineText()
  const stepText = useStepText()
  const waiting = isActive(job) && progress.waiting
  const intro = isActive(job) ? (waiting ? 'queued' : 'running') : job.status
  const { source } = job
  const stages: Stage[] = source && source.type !== 'upload' ? ['download', ...STAGES] : STAGES
  const current = progress.stage ? stages.indexOf(progress.stage) : 0

  return (
    <div {...focus} className="mx-auto grid max-w-2xl gap-6 p-8">
      <Link to="/projects" className="justify-self-start text-sm text-muted hover:text-text">
        ← {t('nav.projects')}
      </Link>
      <PageHeader
        title={source?.title ?? ''}
        intro={
          intro === 'done' || job.error_code === 'no_clips' ? undefined : t(INTRO[intro])
        }
      />
      {!isActive(job) && source && <Problem job={job} source={source} flow={flow} />}
      <div className="flex flex-wrap items-start gap-6 rounded-tk border border-line bg-surface p-5">
        <div className="grid w-56 shrink-0 gap-4 empty:hidden">
          {(job.thumbnail_url || isActive(job)) && (
            <div className="aspect-video overflow-hidden rounded-tk bg-bg">
              <Thumbnail path={job.thumbnail_url} />
            </div>
          )}
          {source && <Credit source={source} />}
          <Analyses job={job} />
        </div>
        <ol className="grid min-w-48 flex-1 gap-1" aria-label={t('projects.stages')}>
          {[...stages, 'ready' as const].map((stage, index) => (
            <StageRow
              key={stage}
              label={t(`projects.stage.${stage}`)}
              notes={
                index !== current
                  ? []
                  : waiting
                    ? [[waitText(progress.stage, job), lineText(job)].filter(Boolean).join(' · ')]
                    : stepText(progress)
              }
              state={index < current ? 'done' : index === current ? 'current' : 'waiting'}
              running={isActive(job) && !waiting}
              progress={progress.stage_progress ?? null}
            />
          ))}
        </ol>
      </div>
      <ErrorNote error={cancel.error} />
      {isActive(job) && (
        <div className="flex flex-wrap gap-2">
          {waiting && job.paused_until && source && (
            <Button
              variant="primary"
              busy={flow.choose.isPending}
              onClick={() => flow.choose.mutate(source)}
            >
              {t('rights.file.choose')}
            </Button>
          )}
          {/* Stopping can take a moment: the job runs on until it notices. */}
          <Button
            busy={cancel.isPending || cancel.isSuccess}
            onClick={() => cancel.mutate(job.id)}
          >
            {t('projects.cancel')}
          </Button>
        </div>
      )}
      {(waiting || job.status === 'cancelled') && <ErrorNote error={flow.choose.error} />}
      <PendingDialogs flow={flow} />
    </div>
  )
}

/** Why a job stopped, and every way to go on. */
function Problem({ job, source, flow }: { job: Job; source: Source; flow: AnalysisFlow }) {
  const { t } = useI18n()
  const { pending, resume, start } = flow
  const returnState = useReturnState()
  const update = useUpdateSettings()
  const step = nextStep(job.error_code)
  // Continuing can show that the file is gone since the first attempt.
  const code = pending?.step === 'file' ? 'file_required' : job.error_code
  const needsFile = isImportProblem(code) && source.file_state !== 'present'
  const [choosing, setChoosing] = useState(false)
  const needsRights =
    choosing || (resume.error instanceof ApiError && resume.error.code === 'rights_required')
  const closeRights = () => {
    setChoosing(false)
    resume.reset()
  }

  return (
    <div className="grid gap-4">
      {needsFile ? (
        <ImportProblem source={source} code={code} flow={flow} />
      ) : (
        job.status === 'failed' &&
        (code === 'no_clips' ? (
          <NoMoment job={job} />
        ) : (
          <ErrorNote error={code === job.error_code && code ? job : (code ?? 'internal')}>
            {job.error_code === 'license_changed' && (
              <Button variant="primary" onClick={() => setChoosing(true)}>
                {t('rights.choose_again')}
              </Button>
            )}
            {step.settings && (
              <Link
                to={`/settings/${step.settings}`}
                state={returnState}
                className="btn btn-secondary"
              >
                {t('projects.settings')}
              </Link>
            )}
            {code?.startsWith('ai_') && (
              <Button
                busy={update.isPending || resume.isPending}
                onClick={() =>
                  update.mutate(
                    { active_provider: 'quick' },
                    { onSuccess: () => resume.mutate({ source, confirmLarge: false }) },
                  )
                }
              >
                {t('settings.next.without_ai')}
              </Button>
            )}
            {step.otherFile && (
              <Link to="/projects" state={ADD_VIDEO} className="btn btn-secondary">
                {t('projects.other')}
              </Link>
            )}
          </ErrorNote>
        ))
      )}
      {pending?.step !== 'confirm' && !needsRights && <ErrorNote error={update.error ?? resume.error} />}
      {!step.noRetry && (
        <Button
          variant={needsFile || code === 'no_clips' ? 'secondary' : 'primary'}
          className="justify-self-start"
          busy={resume.isPending}
          onClick={() => resume.mutate({ source, confirmLarge: false })}
        >
          {t(job.status === 'failed' ? 'projects.retry' : 'projects.resume')}
        </Button>
      )}
      {needsRights && (
        <Dialog title={t('error.rights_required')} onClose={closeRights}>
          <RightsForm
            source={source}
            onConfirmed={async (confirmed) => {
              await start(confirmed)
              closeRights()
            }}
          />
        </Dialog>
      )}
    </div>
  )
}

function StageRow({
  label,
  notes,
  state,
  running,
  progress,
}: {
  label: string
  notes: string[]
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
      {state === 'current' && (running || notes.length > 0) && (
        <div className="col-start-2 grid gap-1.5 py-1.5">
          {running && <ProgressBar value={progress} label={label} />}
          {notes.map((note, index) => (
            <p key={index} className="text-xs text-muted">
              {note}
            </p>
          ))}
        </div>
      )}
    </li>
  )
}
