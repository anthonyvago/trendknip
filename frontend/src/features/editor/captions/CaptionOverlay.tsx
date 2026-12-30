import { useId, useSyncExternalStore, type CSSProperties } from 'react'

import type { CaptionStyle } from '../../../api/clips'
import { captionFont, fontsVersion, measureText, watchFonts } from './fonts'
import {
  karaokeFill,
  layoutCaption,
  strokePixels,
  type Caption,
  type Frame,
  type PlacedWord,
} from './layout'

const SHADOW = '#000000'
const SHADOW_OPACITY = 0.5

/**
 * One caption, drawn in the pixels of the exported frame. SVG places text exactly
 * on the baseline in every browser engine, which CSS boxes do not.
 */
export function CaptionOverlay({
  caption,
  time,
  style,
  position,
  frame,
  className,
}: {
  caption: Caption
  /** Only read by the karaoke animation. */
  time: number
  style: CaptionStyle
  position: number | null
  frame: Frame
  className?: string
}) {
  const id = useId()
  useSyncExternalStore(watchFonts, fontsVersion)

  const { group, active } = caption
  const texts = group.map((word) => word.text)
  const { lines, box } = layoutCaption(texts, active, style, position, frame, measureText)
  const words = lines.flatMap((line) =>
    line.words.map((word) => ({ ...word, y: line.baseline })),
  )
  const font = captionFont(style.font, style.bold)
  const outline = strokePixels(style.outline_width, frame)
  const shadow = style.box ? 0 : strokePixels(style.shadow, frame)
  const accent = style.accent ?? style.primary
  const karaoke = style.animation === 'karaoke'

  const fillOf = (word: PlacedWord) => {
    if (karaoke) return `url(#${id}-${word.position})`
    return style.animation === 'scale' && word.active ? accent : style.primary
  }
  const outlines = (color: string) => (
    <Outlines words={words} color={color} width={outline} font={font} />
  )

  return (
    <svg viewBox={`0 0 ${frame.width} ${frame.height}`} className={className} aria-hidden="true">
      {karaoke &&
        words.map((word) => {
          const fill = karaokeFill(group, word.position, time)
          return (
            <linearGradient
              key={word.position}
              id={`${id}-${word.position}`}
              gradientUnits="userSpaceOnUse"
              x1={word.x}
              x2={word.x + word.width}
            >
              <stop offset={fill} stopColor={accent} />
              <stop offset={fill} stopColor={style.primary} />
            </linearGradient>
          )
        })}
      {style.box && <rect {...box} fill={style.box.color} fillOpacity={style.box.opacity} />}
      {shadow > 0 && (
        <g transform={`translate(${shadow} ${shadow})`} opacity={SHADOW_OPACITY}>
          {outlines(SHADOW)}
        </g>
      )}
      {outline > 0 && outlines(style.outline)}
      {words.map((word) => (
        <text
          key={word.position}
          x={word.x}
          y={word.y}
          fill={fillOf(word)}
          style={{ ...font, fontSize: word.em }}
          data-word={word.position}
          data-active={word.active || undefined}
        >
          {word.text}
        </text>
      ))}
    </svg>
  )
}

function Outlines({
  words,
  color,
  width,
  font,
}: {
  words: (PlacedWord & { y: number })[]
  color: string
  width: number
  font: CSSProperties
}) {
  return (
    <>
      {words.map((word) => (
        <text
          key={word.position}
          x={word.x}
          y={word.y}
          fill={color}
          stroke={color}
          // Half of the stroke falls inside the letters.
          strokeWidth={2 * width}
          strokeLinejoin="round"
          style={{ ...font, fontSize: word.em }}
        >
          {word.text}
        </text>
      ))}
    </>
  )
}
