import { useEffect, useMemo, useState } from 'react'

import type { CaptionStyle } from '../../api/clips'
import { useI18n } from '../../i18n'
import { CaptionOverlay } from '../editor/captions/CaptionOverlay'
import { captionAt, groupWords } from '../editor/captions/layout'

const BACKDROP =
  'bg-[linear-gradient(160deg,color-mix(in_oklab,var(--tk-muted)_70%,var(--tk-bg)),color-mix(in_oklab,var(--tk-muted)_20%,var(--tk-bg)))]'

const WORD_S = 0.45

/** The words of the example, spoken one after the other. */
function useSampleWords() {
  const { t } = useI18n()
  const sample = t('customise.style.sample')
  return useMemo(
    () =>
      sample.split(' ').map((text, index) => ({
        index,
        text,
        start: index * WORD_S,
        end: (index + 1) * WORD_S,
      })),
    [sample],
  )
}

/** Only the part of the frame around the text, so the letters are large enough to judge. */
const SAMPLE_FRAME = { width: 800, height: 1920 }
/** The picture is this wide for its height. */
const SAMPLE_RATIO = 2.5

/** A still for the gallery: the caption with its second word being spoken. */
export function StyleSample({ style }: { style: CaptionStyle }) {
  const words = useSampleWords()
  const group = words.slice(0, Math.min(style.words_per_line, 3))
  // Puts one line in the middle of the picture.
  const middle = SAMPLE_FRAME.width / SAMPLE_RATIO / 2 / SAMPLE_FRAME.height
  return (
    <span
      aria-hidden="true"
      className={`relative block overflow-hidden rounded-tk border border-line ${BACKDROP}`}
      style={{ aspectRatio: SAMPLE_RATIO }}
    >
      <CaptionOverlay
        caption={{ group, active: Math.min(1, group.length - 1) }}
        time={WORD_S * 1.5}
        style={style}
        position={Math.max(0.01, middle - style.size / 2)}
        frame={SAMPLE_FRAME}
        className="absolute bottom-0 left-0 w-full"
      />
    </span>
  )
}

/** Seconds that pass, from 0 to `duration` and over again. */
function useLoop(duration: number): number {
  const [time, setTime] = useState(WORD_S * 1.5)
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    let frame = requestAnimationFrame(function tick(now) {
      setTime((now / 1000) % duration)
      frame = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(frame)
  }, [duration])
  return time
}

const FRAME = { width: 1080, height: 1920 }

/** The whole 9:16 frame, drawn like the export, as if someone speaks the words. */
export function StylePreview({ style }: { style: CaptionStyle }) {
  const { t } = useI18n()
  const words = useSampleWords()
  const time = useLoop(words.length * WORD_S)
  const caption = captionAt(groupWords(words, style.words_per_line), time)
  return (
    <div
      role="img"
      aria-label={t('customise.style.preview')}
      className={`aspect-9/16 w-full overflow-hidden rounded-tk border border-line ${BACKDROP}`}
    >
      {caption && (
        <CaptionOverlay caption={caption} time={time} style={style} position={null} frame={FRAME} />
      )}
    </div>
  )
}
