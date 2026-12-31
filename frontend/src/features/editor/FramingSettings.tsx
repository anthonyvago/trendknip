import type { CropPath, Framing, Ratio } from '../../api/clips'
import { useI18n } from '../../i18n'
import type { Frame } from './captions/layout'
import { Choice } from './Choice'
import { roomToMove } from './framing'
import { Section } from './Section'

const MODES = ['auto', 'center', 'manual', 'fit'] as const
const RATIO_OPTIONS = ['9:16', '1:1', '16:9'] as const

export function FramingSettings({
  framing,
  ratio,
  source,
  warning,
  onFraming,
  onRatio,
}: {
  framing: Framing
  ratio: Ratio
  source: Frame
  /** Why the automatic framing is not what it should be. */
  warning: CropPath['warning']
  onFraming: (framing: Framing) => void
  onRatio: (ratio: Ratio) => void
}) {
  const { t } = useI18n()
  const room = roomToMove(source, ratio)
  const missing = framing.mode === 'auto' ? warning : null
  const fixed = framing.mode === 'manual' && room.x === 0 && room.y === 0

  return (
    <Section
      name="framing"
      title={t('editor.framing')}
      summary={`${ratio} · ${t(`editor.framing.${framing.mode}`)}`}
      notice={missing && <p className="text-bad">{t(`error.${missing}`)}</p>}
    >
      <Choice
        label={t('editor.ratio')}
        value={ratio}
        onChange={onRatio}
        options={RATIO_OPTIONS.map((value) => ({ value, label: value }))}
      />
      <Choice
        label={t('editor.framing.mode')}
        className="grid-cols-2 xl:grid-cols-4"
        value={framing.mode}
        onChange={(mode) => onFraming({ ...framing, mode })}
        options={MODES.map((mode) => ({ value: mode, label: t(`editor.framing.${mode}`) }))}
      />
      {!missing && (
        <p className="text-xs text-muted">
          {t(fixed ? 'editor.framing.fixed' : `editor.framing.${framing.mode}.help`)}
        </p>
      )}
    </Section>
  )
}
