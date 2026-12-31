import { memo } from 'react'

import type { CaptionStyle } from '../../api/clips'
import { useI18n } from '../../i18n'
import { useStyleName } from '../customise/useStyleName'
import { CaptionOverlay } from './captions/CaptionOverlay'
import { Choice } from './Choice'
import { EMPTY_PICTURE } from './Player'
import { Section } from './Section'

/** Shows the lower part of a narrow frame, so the letters are large enough to judge. */
const SAMPLE_FRAME = { width: 400, height: 1920 }
const SAMPLE_POSITION = 0.012

/** Memo: a sample does not change while the video plays. */
const StyleSample = memo(function StyleSample({ style }: { style: CaptionStyle }) {
  const { t } = useI18n()
  // Two words: one plain, one being spoken.
  const group = t('editor.captions.sample')
    .split(' ')
    .map((text, index) => ({ index, text, start: index, end: index + 1 }))
  return (
    <span
      className="relative mb-1 block h-10 w-full overflow-hidden rounded-tk"
      style={{ background: EMPTY_PICTURE }}
    >
      <CaptionOverlay
        caption={{ group, active: 1 }}
        time={1.5}
        style={style}
        position={SAMPLE_POSITION}
        frame={SAMPLE_FRAME}
        className="absolute bottom-0 left-1/2 w-full max-w-28 -translate-x-1/2"
      />
    </span>
  )
})

export function CaptionSettings({
  styles,
  styleId,
  position,
  placedAt,
  covered,
  guide,
  onGuide,
  onClear,
  onStyle,
  onPosition,
}: {
  styles: CaptionStyle[]
  styleId: string
  position: number | null
  /** Where the captions are when the user did not choose a height. */
  placedAt: number | undefined
  /** Apps put their own texts over the captions. */
  covered: boolean
  /** Whether the guide shows, or `null` when this shape has no covered areas. */
  guide: boolean | null
  onGuide: (show: boolean) => void
  /** Put the captions where nothing covers them. */
  onClear: () => void
  onStyle: (id: string) => void
  /** `null` goes back to the position of the style. */
  onPosition: (position: number | null) => void
}) {
  const { t } = useI18n()
  const styleName = useStyleName()
  const current = styles.find((style) => style.id === styleId)
  const shown = position ?? placedAt ?? 0

  return (
    <Section
      name="captions"
      title={t('editor.captions')}
      summary={current ? styleName(current) : ''}
      notice={
        covered && (
          <p>
            {t('editor.captions.covered')}{' '}
            <button
              type="button"
              className="cursor-pointer underline underline-offset-2 hover:text-accent"
              onClick={onClear}
            >
              {t('editor.captions.clear')}
            </button>
          </p>
        )
      }
    >
      <Choice
        label={t('editor.captions.style')}
        className="grid-cols-2 xl:grid-cols-4"
        value={styleId}
        onChange={onStyle}
        options={styles.map((style) => ({
          value: style.id,
          label: styleName(style),
          content: <StyleSample style={style} />,
        }))}
      />
      <div className="flex items-center gap-3 text-xs">
        <label className="flex flex-1 items-center gap-3 text-muted">
          {t('editor.captions.position')}
          <input
            type="range"
            className="min-w-0 flex-1 accent-accent"
            min={0.02}
            max={0.85}
            step={0.01}
            value={shown}
            aria-valuetext={t('editor.captions.height', { percent: Math.round(shown * 100) })}
            onChange={(event) => onPosition(event.target.valueAsNumber)}
          />
        </label>
        <button
          type="button"
          className="text-muted underline underline-offset-2 not-disabled:hover:text-text disabled:opacity-50"
          disabled={position === null}
          onClick={() => onPosition(null)}
        >
          {t('editor.captions.reset')}
        </button>
      </div>
      {guide !== null && (
        <label className="flex cursor-pointer items-center gap-2 text-xs">
          <input
            type="checkbox"
            className="accent-accent"
            checked={guide}
            onChange={(event) => onGuide(event.target.checked)}
          />
          {t('editor.captions.guide')}
        </label>
      )}
    </Section>
  )
}
