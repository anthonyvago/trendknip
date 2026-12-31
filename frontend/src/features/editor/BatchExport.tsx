import { useState } from 'react'

import { reveal } from '../../api/bridge'
import {
  batchesOf,
  hasCurrentFile,
  isApproved,
  useCancelBatch,
  useExportApproved,
  useExportTasks,
  type Clip,
} from '../../api/clips'
import { ApiError } from '../../api/client'
import { formatBytes } from '../../app/format'
import { useFocusAfterChange } from '../../app/useFocusAfterChange'
import { Button, ErrorNote, ProgressBar, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { revealLabel } from './platform'

/** This column is narrow, and the list of clips needs the room. */
const COMPACT = 'px-2! py-1! text-xs!'

/** Summaries the user closed. The backend keeps the tasks for a while. */
const closed = new Set<string>()

/** Exports every approved clip of the project, and says how that went. */
export function BatchExport({
  jobId,
  clips,
  saveFirst,
  canExport,
  className = '',
}: {
  jobId: string
  clips: Clip[]
  /** Export uses what is saved. False when saving failed. */
  saveFirst: () => Promise<boolean>
  /** False while the video file is missing. */
  canExport: boolean
  className?: string
}) {
  const { t, language } = useI18n()
  const errorText = useErrorText()
  const [, setClosed] = useState(0)
  const panel = useFocusAfterChange<HTMLDivElement>()
  const tasks = useExportTasks()
  const start = useExportApproved()
  const cancel = useCancelBatch()

  const batch = batchesOf(tasks.data ?? [])
    .filter(({ id, projectId }) => projectId === jobId && !closed.has(id))
    .at(-1)
  const waiting = clips.filter((clip) => isApproved(clip) && !hasCurrentFile(clip)).length
  const error = start.error ?? cancel.error
  if (!batch && !waiting && !error) return null

  const run = async () => {
    if (await saveFirst()) start.mutate(jobId)
  }
  const space =
    error instanceof ApiError && error.code === 'batch_disk_full'
      ? { needed: Number(error.data.needed_bytes), free: Number(error.data.free_bytes) }
      : null
  const file = batch?.done.at(-1)?.export
  const skipped = start.data?.tasks[0]?.batch === batch?.id ? (start.data?.skipped ?? 0) : 0

  return (
    <section {...panel} aria-label={t('editor.batch')} className={`text-xs ${className}`}>
      <div className="grid gap-2">
        <ErrorNote error={error}>
          {space && (
            <p>
              {t('editor.batch.space', {
                needed: formatBytes(space.needed, language),
                free: formatBytes(space.free, language),
              })}
            </p>
          )}
        </ErrorNote>
        {batch?.active && (
          <>
            <p className="tabular-nums">
              {t('editor.batch.running', { number: batch.number, count: batch.tasks.length })}
            </p>
            <ProgressBar value={batch.progress} label={t('editor.batch')} />
            <Button className={COMPACT} busy={cancel.isPending} onClick={() => cancel.mutate(batch.id)}>
              {t('editor.batch.cancel')}
            </Button>
          </>
        )}
        {/* Always there: screen readers only announce changes in a region they already know. */}
        <div role="status" className="grid gap-1 empty:hidden">
          {batch && !batch.active && (
            <>
              <p>
                {t('editor.batch.done', { done: batch.done.length, count: batch.tasks.length })}
              </p>
              {skipped > 0 && (
                <p className="text-muted">{t('editor.batch.skipped', { count: skipped })}</p>
              )}
              {batch.failed.map((task) => (
                <p key={task.id} className="break-words text-bad">
                  {task.clip_title}: {errorText(task.error_code)}
                </p>
              ))}
            </>
          )}
        </div>
        {batch && !batch.active && (
          <div className="flex flex-wrap gap-2">
            {file && (
              <Button className={COMPACT} onClick={() => void reveal(file.path)}>{t(revealLabel)}</Button>
            )}
            <Button
              variant="quiet"
              className={COMPACT}
              onClick={() => {
                closed.add(batch.id)
                setClosed(closed.size)
              }}
            >
              {t('editor.close')}
            </Button>
          </div>
        )}
        {!batch?.active && waiting > 0 && (
          <Button
            className={COMPACT}
            disabled={!canExport}
            busy={start.isPending}
            onClick={() => void run()}
          >
            {t('editor.batch.start', { count: waiting })}
          </Button>
        )}
      </div>
    </section>
  )
}
