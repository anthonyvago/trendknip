import { useState } from 'react'
import { Link } from 'react-router-dom'

import { reveal } from '../../api/bridge'
import {
  isRendering,
  useCancelExport,
  useExportClip,
  useExportTasks,
  type Clip,
  type ClipStatus,
  type Export,
  type ExportTask,
} from '../../api/clips'
import { useFocusAfterChange } from '../../app/useFocusAfterChange'
import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { ExportOptions } from './ExportOptions'
import { revealLabel } from './platform'

/** What there is to say about the file of a clip. */
function exportState(latest: Export | undefined, task: ExportTask | undefined): MessageKey | null {
  if (task) return task.status === 'queued' ? 'editor.export.queued' : 'editor.export.running'
  if (!latest) return null
  if (!latest.exists) return 'editor.exported.gone'
  return latest.is_current ? 'editor.exported' : 'editor.exported.changed'
}

/** The next step for a clip: approve it, export it, and then show the file. */
export function ClipActions({
  clip,
  onStatus,
  saveFirst,
  canExport,
}: {
  clip: Clip
  onStatus: (status: ClipStatus) => void
  /** Export uses what is saved. False when saving failed. */
  saveFirst: () => Promise<boolean>
  /** False while the video file is missing. */
  canExport: boolean
}) {
  const { t } = useI18n()
  const [options, setOptions] = useState(false)
  const panel = useFocusAfterChange<HTMLDivElement>()
  const tasks = useExportTasks()
  const exportClip = useExportClip()
  const cancel = useCancelExport()

  const own = tasks.data?.filter((task) => task.clip_id === clip.id) ?? []
  const running = own.find(isRendering)
  const failed = own.at(-1)?.status === 'failed' ? own.at(-1) : undefined
  const approved = clip.status === 'kept' || clip.status === 'exported'
  const latest = clip.exports[0]
  const isReady = latest?.exists && latest.is_current
  const message = approved || running ? exportState(latest, running) : null
  const start = async () => {
    if (await saveFirst()) exportClip.mutate(clip.id)
  }

  const exportButton = (variant: 'primary' | 'secondary') => (
    <Button
      variant={variant}
      className={variant === 'primary' ? 'w-full' : 'flex-1'}
      disabled={!canExport}
      busy={exportClip.isPending}
      onClick={() => void start()}
    >
      {t(latest ? 'editor.export.again' : 'editor.export')}
    </Button>
  )
  const rejectButton = (
    <Button onClick={() => onStatus('discarded')}>{t('editor.reject')}</Button>
  )

  return (
    <div {...panel} className="grid gap-2">
      <ErrorNote error={exportClip.error ?? cancel.error ?? failed?.error_code} />
      {/* Always there: screen readers only announce changes in a region they already know. */}
      <p role="status" className="text-xs break-words text-muted empty:hidden">
        {message && t(message, { name: latest?.filename ?? '' })}
      </p>

      {running && (
        <>
          <ProgressBar value={running.progress} label={t('editor.export.running')} />
          <Button busy={cancel.isPending} onClick={() => cancel.mutate(running.id)}>
            {t('editor.export.cancel')}
          </Button>
        </>
      )}
      {!running && !approved && (
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" className="flex-1" onClick={() => onStatus('kept')}>
            {t('editor.approve')}
          </Button>
          {clip.status === 'candidate' && rejectButton}
        </div>
      )}
      {!running && approved && (
        <>
          {!canExport && <p className="text-xs text-muted">{t('editor.export.no_file')}</p>}
          {isReady ? (
            <Button variant="primary" onClick={() => void reveal(latest.path)}>
              {t(revealLabel)}
            </Button>
          ) : (
            exportButton('primary')
          )}
          <div className="flex flex-wrap gap-2">
            {isReady && exportButton('secondary')}
            {latest?.exists && !isReady && (
              <Button className="flex-1" onClick={() => void reveal(latest.path)}>
                {t('editor.reveal.old')}
              </Button>
            )}
            {rejectButton}
          </div>
          <div className="flex flex-wrap justify-between">
            <Button variant="quiet" onClick={() => setOptions(true)}>
              {t('editor.export.options')}
            </Button>
            <Link to={`/publish?clips=${clip.id}`} className="btn btn-quiet">
              {t('editor.publish')}
            </Link>
          </div>
        </>
      )}
      {options && <ExportOptions onClose={() => setOptions(false)} />}
    </div>
  )
}
