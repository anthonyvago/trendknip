import type { Clip } from '../../api/clips'
import { waitsForExport } from '../../api/clips'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'

export interface Decision {
  status: 'kept' | 'discarded'
  /** The step in the history. While it is the last one, "undo" is about this. */
  step: object
}

/** Says what just happened to a clip, because the screen already shows the next one. */
export function DecisionNote({
  decision,
  clips,
  onUndo,
  canExport,
  onExport,
}: {
  decision: Decision | null
  clips: readonly Clip[]
  onUndo: () => void
  /** False without the video file, and once the export has started. */
  canExport: boolean
  onExport: () => void
}) {
  const { t } = useI18n()
  const finished = decision !== null && !clips.some(({ status }) => status === 'candidate')
  const waiting = clips.filter(waitsForExport).length
  return (
    <div className={decision ? 'mb-3 flex flex-wrap items-center gap-2' : ''}>
      {/* Always there: screen readers only announce changes in a region they already know. */}
      <p role="status" className="text-xs text-muted empty:hidden">
        {decision && t(`editor.decided.${decision.status}`)}
        {finished && ` ${t('editor.decided.all')}`}
      </p>
      {decision && (
        <Button className="btn-small" onClick={onUndo}>
          {t('editor.shortcut.undo')}
        </Button>
      )}
      {finished && canExport && waiting > 0 && (
        <Button className="btn-small" onClick={onExport}>
          {t('editor.decided.export', { count: waiting })}
        </Button>
      )}
    </div>
  )
}
