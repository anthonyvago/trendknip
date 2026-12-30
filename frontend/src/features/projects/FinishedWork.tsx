import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { isRendering, useExportTasks, type ExportTask } from '../../api/clips'
import { isActive, useJobs, type Job } from '../../api/projects'
import { useI18n, type MessageKey } from '../../i18n'

interface Finished {
  id: string
  text: MessageKey
  title: string
  projectId: string
  to: string
}

const ofJob = (job: Job): Finished => ({
  id: job.id,
  text: job.status === 'done' ? 'projects.finished.analysis' : 'projects.finished.analysis_failed',
  title: job.source?.title ?? '',
  projectId: job.id,
  to: `/projects/${job.id}`,
})

const ofExport = (task: ExportTask): Finished => ({
  id: task.id,
  text: task.status === 'done' ? 'projects.finished.export' : 'projects.finished.export_failed',
  title: task.clip_title,
  projectId: task.job_id,
  to: `/projects/${task.job_id}?clip=${task.clip_id}`,
})

const hasEnded = ({ status }: { status: string }) => status === 'done' || status === 'failed'

/** The items that were being worked on the last time and have ended since. */
function useEnded<T extends { id: string; status: string }>(
  items: T[] | undefined,
  isBusy: (item: T) => boolean,
  onEnded: (items: T[]) => void,
) {
  const busy = useRef(new Set<string>())
  const report = useRef(onEnded)
  useEffect(() => {
    report.current = onEnded
  })
  useEffect(() => {
    if (!items) return
    const ended = items.filter((item) => busy.current.has(item.id) && hasEnded(item))
    busy.current = new Set(items.filter(isBusy).map(({ id }) => id))
    if (ended.length) report.current(ended)
  }, [items, isBusy])
}

/**
 * Analyses and exports that ended while the user was looking at something else. They
 * count as seen once the user opens the project, or the list of projects.
 */
export function useFinishedWork() {
  const { pathname } = useLocation()
  const [items, setItems] = useState<Finished[]>([])
  const isSeen = ({ projectId }: Finished) =>
    pathname === '/projects' || pathname === `/projects/${projectId}`

  const add = (ended: Finished[]) => {
    const unseen = ended.filter((item) => !isSeen(item))
    if (unseen.length) setItems((known) => [...known, ...unseen])
  }
  useEnded(useJobs().data, isActive, (jobs) => add(jobs.map(ofJob)))
  useEnded(useExportTasks().data, isRendering, (tasks) =>
    // Sending a post has its own progress on the Publish screen.
    add(tasks.filter(({ for_post }) => !for_post).map(ofExport)),
  )

  const unseen = items.filter((item) => !isSeen(item))
  if (unseen.length < items.length) setItems(unseen)
  return { unseen, dismiss: (id: string) => setItems(items.filter((item) => item.id !== id)) }
}

export type FinishedWork = ReturnType<typeof useFinishedWork>

export function FinishedBadge({ work }: { work: FinishedWork }) {
  const { t } = useI18n()
  const count = work.unseen.length
  if (!count) return null
  return (
    <span className="ml-2 rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-on-accent">
      <span aria-hidden="true">{count}</span>
      <span className="sr-only">{t('projects.finished.badge', { count })}</span>
    </span>
  )
}

/** In the menu, so it never covers what the user is doing. */
export function FinishedNote({ work, className = '' }: { work: FinishedWork; className?: string }) {
  const { t } = useI18n()
  const latest = work.unseen.at(-1)
  return (
    // Always there: screen readers only announce changes in a region they already know.
    <div role="status" className={className}>
      {latest && (
        <div className="grid gap-2 rounded-tk border border-line bg-bg p-3 text-xs">
          <p className="line-clamp-4 break-words">{t(latest.text, { title: latest.title })}</p>
          <p className="flex flex-wrap gap-x-3 gap-y-1">
            <Link to={latest.to} className="font-semibold underline underline-offset-2">
              {t('projects.finished.open')}
            </Link>
            <button
              type="button"
              className="cursor-pointer text-muted hover:text-text"
              onClick={() => work.dismiss(latest.id)}
            >
              {t('projects.finished.dismiss')}
            </button>
          </p>
        </div>
      )}
    </div>
  )
}
