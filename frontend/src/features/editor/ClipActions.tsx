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
} from '../../api/clips'
import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ExportOptions } from './ExportOptions'
import { revealLabel } from './platform'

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
  const tasks = useExportTasks()
  const exportClip = useExportClip()
  const cancel = useCancelExport()

  const own = tasks.data?.filter((task) => task.clip_id === clip.id) ?? []
  const running = own.find(isRendering)
  const failed = own.at(-1)?.status === 'failed' ? own.at(-1) : undefined
  const latest = clip.exports[0]
  const start = async () => {
    if (await saveFirst()) exportClip.mutate(clip.id)
  }

  if (running) {
    return (
      <div className="grid gap-2 text-sm">
        <p>{t(running.status === 'queued' ? 'editor.export.queued' : 'editor.export.running')}</p>
        <ProgressBar value={running.progress} label={t('editor.export.running')} />
        <Button busy={cancel.isPending} onClick={() => cancel.mutate(running.id)}>
          {t('editor.export.cancel')}
        </Button>
      </div>
    )
  }

  const exportButton = (variant: 'primary' | 'secondary', label: 'editor.export' | 'editor.export.again') => (
    <Button variant={variant} className="flex-1" disabled={!canExport} busy={exportClip.isPending} onClick={() => void start()}>
      {t(label)}
    </Button>
  )
  const optionsButton = (
    <Button variant="quiet" onClick={() => setOptions(true)}>
      {t('editor.export.options')}
    </Button>
  )

  return (
    <div className="grid gap-2">
      <ErrorNote error={exportClip.error ?? cancel.error ?? failed?.error_code} />
      {clip.status === 'exported' && latest && (
        <p className="truncate text-xs text-muted" title={latest.path}>
          {t(latest.exists ? 'editor.exported' : 'editor.exported.gone', {
            name: latest.filename,
          })}
        </p>
      )}
      {!canExport && (clip.status === 'kept' || clip.status === 'exported') && (
        <p className="text-xs text-muted">{t('editor.export.no_file')}</p>
      )}
      <div className="flex flex-wrap gap-2">
        {(clip.status === 'candidate' || clip.status === 'discarded') && (
          <Button variant="primary" className="flex-1" onClick={() => onStatus('kept')}>
            {t('editor.approve')}
          </Button>
        )}
        {clip.status === 'candidate' && (
          <Button onClick={() => onStatus('discarded')}>{t('editor.reject')}</Button>
        )}
        {clip.status === 'kept' && (
          <>
            {exportButton('primary', 'editor.export')}
            {optionsButton}
          </>
        )}
        {clip.status === 'exported' && (
          <>
            {latest?.exists && (
              <Button variant="primary" className="w-full" onClick={() => void reveal(latest.path)}>
                {t(revealLabel)}
              </Button>
            )}
            {exportButton(latest?.exists ? 'secondary' : 'primary', 'editor.export.again')}
            {optionsButton}
          </>
        )}
      </div>
      {(clip.status === 'kept' || clip.status === 'exported') && (
        <Link to={`/publish?clips=${clip.id}`} className="btn btn-quiet">
          {t('editor.publish')}
        </Link>
      )}
      {options && <ExportOptions onClose={() => setOptions(false)} />}
    </div>
  )
}
