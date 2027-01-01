import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { batchesOf, useExportApproved, useExportTasks } from '../../api/clips'
import { useCreationAction, useDeleteCreation, type Creation } from '../../api/create'
import { formatDateTime } from '../../app/format'
import { Button, Dialog, ErrorNote, ProgressBar, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LinkButton, More } from '../settings/fields'
import { LINKS } from '../settings/links'
import { CostQuestion } from './CostQuestion'
import { VideoCard } from './VideoCard'

const MAX_VIDEOS = 10

/** What to know before posting something that the app made. Folded, and only once there is a video. */
function BeforePosting({ disclose, stock }: { disclose: boolean; stock: boolean }) {
  const { t } = useI18n()
  return (
    <More label={t('create.posting')}>
      <div className="grid max-w-prose gap-3 text-sm">
        <p>{t('create.posting.fiction')}</p>
        <p>{t(
          disclose
            ? 'create.posting.altered.yes'
            : stock
              ? 'create.posting.altered.stock'
              : 'create.posting.altered.no',
        )}</p>
        {stock && <p>{t('stock.people')}</p>}
        <p>{t('create.posting.shared')}</p>
        <p>{t('create.posting.many')}</p>
        <div className="flex flex-wrap gap-2">
          <LinkButton href={LINKS.youtubeAltered}>{t('create.posting.altered.link')}</LinkButton>
          <LinkButton href={LINKS.youtubeInauthentic}>{t('create.posting.many.link')}</LinkButton>
        </div>
      </div>
    </More>
  )
}

/** Exports every finished video, and says how that goes. */
function ExportAll({ jobId, single }: { jobId: string; single: boolean }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const start = useExportApproved()
  const batch = batchesOf(useExportTasks().data ?? [])
    .filter(({ projectId }) => projectId === jobId)
    .at(-1)
  return (
    <>
      <Button busy={start.isPending || Boolean(batch?.active)} onClick={() => start.mutate(jobId)}>
        {t(single ? 'create.export' : 'create.export_all')}
      </Button>
      <div role="status" className="grid w-full max-w-md gap-1.5 text-sm empty:hidden">
        {batch?.active && (
          <>
            <p>{t('editor.batch.running', { number: batch.number, count: batch.tasks.length })}</p>
            <ProgressBar value={batch.progress} label={t('editor.batch')} />
          </>
        )}
        {batch && !batch.active && (
          <p>{t('editor.batch.done', { done: batch.done.length, count: batch.tasks.length })}</p>
        )}
        {batch?.failed.map((task) => (
          <p key={task.id} className="text-bad wrap-anywhere">
            {task.clip_title}: {errorText(task)}
          </p>
        ))}
      </div>
      <ErrorNote error={start.error} />
    </>
  )
}

/** One prompt and its videos. A single video gets the screen to itself. */
export function CreationView({
  creation,
  isNew = false,
}: {
  creation: Creation
  /** The user asked for it just now. */
  isNew?: boolean
}) {
  const { t, language } = useI18n()
  const { id, prompt, plan, status, cost, job_id, videos } = creation
  const action = useCreationAction(id)
  const remove = useDeleteCreation()
  const [deleting, setDeleting] = useState(false)
  const section = useRef<HTMLElement>(null)
  useEffect(() => {
    if (isNew) section.current?.scrollIntoView({ block: 'start', behavior: 'smooth' })
  }, [isNew])
  const busy = status === 'working' || status === 'asks'
  const done = videos.filter((video) => video.status === 'done').length
  const only = videos.length === 1 ? videos[0]! : null
  const title = prompt || t('create.own_stories.short')
  const canExport = job_id !== null && done > 0 && !busy

  return (
    <section
      ref={section}
      aria-label={title}
      className="grid grid-cols-1 gap-5 border-t border-line pt-6"
    >
      <header className="flex flex-wrap items-start gap-x-6 gap-y-3">
        <div className="min-w-64 flex-1">
          <h2
            title={title}
            className={`line-clamp-2 leading-snug wrap-anywhere ${only ? 'text-sm text-muted' : 'font-display text-lg font-semibold'}`}
          >
            {title}
          </h2>
          {!only && (
            <p role="status" className="mt-1 text-sm text-muted">
              {t('create.ready', { done, count: videos.length })}
              {' · '}
              {t(`create.language.${plan.language}`)}
              {' · '}
              {formatDateTime(creation.created_at, language)}
            </p>
          )}
        </div>
        {!only && (
          <div className="flex flex-wrap gap-2">
            {busy && (
              <Button busy={action.isPending} onClick={() => action.mutate('cancel')}>
                {t('create.cancel_all')}
              </Button>
            )}
            {!busy && videos.some((video) => video.status === 'cancelled') && (
              <Button
                variant="primary"
                busy={action.isPending}
                onClick={() => action.mutate('resume')}
              >
                {t('create.resume')}
              </Button>
            )}
            {job_id && done > 0 && (
              <Link to={`/projects/${job_id}`} className="btn btn-secondary">
                {t('create.open_editor')}
              </Link>
            )}
            {canExport && <ExportAll jobId={job_id} single={false} />}
          </div>
        )}
      </header>
      {status === 'asks' && cost && <CostQuestion creationId={id} cost={cost} />}
      {only ? (
        <VideoCard large creation={creation} video={only}>
          {canExport && <ExportAll single jobId={job_id} />}
        </VideoCard>
      ) : (
        <ul
          aria-label={t('create.videos')}
          className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,20rem),1fr))] gap-3"
        >
          {videos.map((video) => (
            <li key={video.id}>
              <VideoCard creation={creation} video={video} />
            </li>
          ))}
        </ul>
      )}
      <ErrorNote error={action.error} />
      {videos.some((video) => video.story?.to_check) && (
        <p className="text-sm">{t('create.posting.check')}</p>
      )}
      {done > 0 && (
        <BeforePosting
          disclose={videos.some((video) => video.disclose)}
          stock={videos.some((video) =>
            video.story?.scenes.some(
              ({ picture }) => picture?.source === 'pexels' || picture?.source === 'pixabay',
            ),
          )}
        />
      )}
      {!busy && (
        <div className="flex flex-wrap gap-2">
          {prompt && videos.length < MAX_VIDEOS && (
            <Button busy={action.isPending} onClick={() => action.mutate('videos')}>
              {t('create.one_more')}
            </Button>
          )}
          <Button variant="quiet" onClick={() => setDeleting(true)}>
            {t('create.delete')}
          </Button>
        </div>
      )}
      {deleting && (
        <Dialog
          title={t('create.delete.title')}
          onClose={() => setDeleting(false)}
          footer={
            <>
              <Button onClick={() => setDeleting(false)}>{t('create.cancel')}</Button>
              <Button variant="danger" busy={remove.isPending} onClick={() => remove.mutate(id)}>
                {t('create.delete')}
              </Button>
            </>
          }
        >
          <p>{t(job_id ? 'create.delete.text_project' : 'create.delete.text')}</p>
          <ErrorNote error={remove.error} />
        </Dialog>
      )}
    </section>
  )
}
