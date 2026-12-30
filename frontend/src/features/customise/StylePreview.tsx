import { useEffect, useState, type CSSProperties } from 'react'

import type { CaptionStyle } from '../../api/customise'
import { useI18n } from '../../i18n'

/** Outline and shadow of a style are in pixels on a frame of this height. */
const REFERENCE_HEIGHT = 1920
const WORD_MS = 450

interface CaptionLineProps {
  style: CaptionStyle
  /** The words on screen together. */
  words: string[]
  /** Index of the word being spoken. */
  active: number
}

/**
 * One moment of the captions, as wide as its frame. The frame sets `--frame-height`.
 * An approximation of the export: the editor's own overlay can take its place.
 */
function CaptionLine({ style, words, active }: CaptionLineProps) {
  const pixels = (value: number) => `calc(var(--frame-height) * ${value / REFERENCE_HEIGHT})`
  const text: CSSProperties = {
    fontFamily: `'${style.font}', sans-serif`,
    fontSize: `calc(var(--frame-height) * ${style.size * style.css_font_scale})`,
    fontWeight: style.bold ? 700 : 400,
    lineHeight: 1.25,
    color: style.primary,
    textTransform: style.all_caps ? 'uppercase' : undefined,
    // The stroke lies half inside the letter, so it needs twice the width.
    WebkitTextStroke: style.box ? undefined : `${pixels(style.outline_width * 2)} ${style.outline}`,
    paintOrder: 'stroke fill',
    textShadow: style.shadow
      ? `${pixels(style.shadow)} ${pixels(style.shadow)} 0 ${style.outline}`
      : undefined,
  }
  const box: CSSProperties | undefined = style.box
    ? {
        background: `color-mix(in srgb, ${style.box.color} ${style.box.opacity * 100}%, transparent)`,
        padding: `0 ${pixels(20)}`,
        boxDecorationBreak: 'clone',
        WebkitBoxDecorationBreak: 'clone',
      }
    : undefined

  const wordStyle = (index: number): CSSProperties | undefined => {
    if (!style.accent || style.animation === 'none') return undefined
    if (style.animation === 'karaoke') {
      return index <= active ? { color: style.accent } : undefined
    }
    if (index !== active) return undefined
    return { color: style.accent, fontSize: `${style.scale_percent}%` }
  }

  return (
    <p className="px-[4%] text-center" style={text}>
      <span style={box}>
        {words.map((word, index) => (
          <span key={index}>
            {index > 0 && ' '}
            <span style={wordStyle(index)}>{word}</span>
          </span>
        ))}
      </span>
    </p>
  )
}

const BACKDROP =
  'bg-[linear-gradient(160deg,color-mix(in_oklab,var(--tk-muted)_70%,var(--tk-bg)),color-mix(in_oklab,var(--tk-muted)_20%,var(--tk-bg)))]'

/** A still for the gallery: the caption itself, large enough to judge. */
export function StyleSample({ style }: { style: CaptionStyle }) {
  const { t } = useI18n()
  const words = t('customise.style.sample').split(' ').slice(0, Math.min(style.words_per_line, 4))
  return (
    <span
      aria-hidden="true"
      className={`grid h-24 content-center overflow-hidden rounded-tk border border-line ${BACKDROP}`}
      style={{ '--frame-height': '34rem' } as CSSProperties}
    >
      <CaptionLine style={style} words={words} active={1} />
    </span>
  )
}

/** The whole 9:16 frame, with the words lighting up as if someone speaks. */
export function StylePreview({ style }: { style: CaptionStyle }) {
  const { t } = useI18n()
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const timer = setInterval(() => setTick((value) => value + 1), WORD_MS)
    return () => clearInterval(timer)
  }, [])

  const words = t('customise.style.sample').split(' ')
  const spoken = tick % words.length
  const start = spoken - (spoken % style.words_per_line)
  return (
    <div
      role="img"
      aria-label={t('customise.style.preview')}
      className={`relative aspect-9/16 w-full overflow-hidden rounded-tk border border-line ${BACKDROP}`}
      style={{ containerType: 'size' }}
    >
      <div
        className="absolute inset-x-0"
        style={{ '--frame-height': '100cqh', bottom: `${style.position * 100}%` } as CSSProperties}
      >
        <CaptionLine
          style={style}
          words={words.slice(start, start + style.words_per_line)}
          active={spoken - start}
        />
      </div>
    </div>
  )
}
