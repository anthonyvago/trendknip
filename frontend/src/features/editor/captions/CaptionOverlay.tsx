import { useId, useSyncExternalStore, type CSSProperties } from 'react'

import type { CaptionStyle } from '../../../api/clips'
import { captionFont, fontsVersion, measureText, watchFonts } from './fonts'
import {
  karaokeFill,
  layoutCaption,
  strokePixels,
  type Caption,
  type Frame,
  type PlacedPiece,
} from './layout'

const SHADOW = '#000000'
const SHADOW_OPACITY = 0.5

type Piece = PlacedPiece & { key: number }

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
  const layout = layoutCaption(texts, active, style, position, frame, measureText)
  const { box, direction } = layout
  const pieces = layout.lines
    .flatMap((line) => line.pieces.map((piece) => ({ ...piece, y: line.baseline })))
    .map((piece, key) => ({ ...piece, key }))
  const font: CSSProperties = {
    ...captionFont(style.font, style.bold),
    ...(direction ? { direction, textAnchor: 'middle' } : {}),
  }
  const outline = strokePixels(style.outline_width, frame)
  const shadow = style.box ? 0 : strokePixels(style.shadow, frame)
  const accent = style.accent ?? style.primary
  const karaoke = style.animation === 'karaoke' && !direction

  // A line that runs to the left is one text, placed by its middle.
  const xOf = (piece: PlacedPiece) => (direction ? piece.x + piece.width / 2 : piece.x)
  const fillOf = (piece: Piece) => {
    if (karaoke) return `url(#${id}-${piece.key})`
    return style.animation === 'scale' && piece.active ? accent : style.primary
  }
  const outlines = (color: string) =>
    pieces.map((piece) => (
      <text
        key={piece.key}
        x={xOf(piece)}
        y={piece.y}
        fill={color}
        stroke={color}
        // Half of the stroke falls inside the letters.
        strokeWidth={2 * outline}
        strokeLinejoin="round"
        style={{ ...font, fontSize: piece.em }}
      >
        {piece.text}
      </text>
    ))

  return (
    <svg viewBox={`0 0 ${frame.width} ${frame.height}`} className={className} aria-hidden="true">
      {karaoke &&
        pieces.map((piece) => {
          const spoken = karaokeFill(caption, piece.position, time)
          const fill = Math.min(1, Math.max(0, (spoken - piece.from) / (piece.to - piece.from)))
          return (
            <linearGradient
              key={piece.key}
              id={`${id}-${piece.key}`}
              gradientUnits="userSpaceOnUse"
              x1={piece.x}
              x2={piece.x + piece.width}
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
      {pieces.map((piece) => (
        <text
          key={piece.key}
          x={xOf(piece)}
          y={piece.y}
          fill={fillOf(piece)}
          style={{ ...font, fontSize: piece.em }}
          data-word={piece.position}
          data-active={piece.active || undefined}
        >
          {piece.text}
        </text>
      ))}
    </svg>
  )
}
