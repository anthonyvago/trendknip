/**
 * Lays out captions the way libass does in the export, so the preview shows the
 * same lines in the same place (SPECIFICATION.md, 8.2). `e2e/captions.spec.ts`
 * compares both.
 */
import type { CaptionStyle } from '../../../api/clips'

export interface TimedWord {
  index: number
  text: string
  start: number
  end: number
}

export interface Frame {
  width: number
  height: number
}

/** Width of a text in em. */
export type Measure = (font: CaptionStyle['font'], bold: boolean, text: string) => number

/** A pause longer than this starts a new caption. */
const MAX_GAP_S = 0.4
/** Side margin as a fraction of the height. */
const SIDE_MARGIN = 0.03
/** Room around the text in the background box, as a fraction of the line height. */
const BOX_PADDING = 0.12
/** Outline and shadow are given in pixels for a frame of this height. */
const REFERENCE_HEIGHT = 1920
/**
 * How far a line reaches below the baseline, in em. libass uses the Windows
 * metrics of the font, which browsers do not expose.
 */
const DESCENT: Record<CaptionStyle['font'], number> = {
  Anton: 674 / 2048,
  Inter: 660 / 2048,
  Archivo: 410 / 1000,
}

const SENTENCE_END = /[.!?…]+["'”’)\]]*$/

export function groupWords(words: readonly TimedWord[], maxWords: number): TimedWord[][] {
  const groups: TimedWord[][] = []
  let current: TimedWord[] = []
  for (const word of words) {
    const last = current.at(-1)
    if (
      last &&
      (word.start - last.end > MAX_GAP_S ||
        current.length >= maxWords ||
        SENTENCE_END.test(last.text.trim()))
    ) {
      groups.push(current)
      current = []
    }
    current.push(word)
  }
  if (current.length) groups.push(current)
  return groups
}

export interface Caption {
  group: readonly TimedWord[]
  /** Position in the group of the word being spoken. */
  active: number
}

/** The caption on screen at `time`. */
export function captionAt(groups: readonly TimedWord[][], time: number): Caption | null {
  let low = 0
  let high = groups.length - 1
  while (low < high) {
    const middle = Math.ceil((low + high) / 2)
    if (groups[middle]![0]!.start <= time) low = middle
    else high = middle - 1
  }
  const group = groups[low]
  if (!group || time < group[0]!.start || time >= group.at(-1)!.end) return null
  return { group, active: group.filter((word) => word.start <= time).length - 1 }
}

export interface PlacedWord {
  text: string
  /** Position in the group. */
  position: number
  x: number
  width: number
  /** Font size in pixels. */
  em: number
  active: boolean
}

export interface CaptionLine {
  words: PlacedWord[]
  baseline: number
}

export interface Box {
  x: number
  y: number
  width: number
  height: number
}

/** Split into lines that fit, then even out neighbouring lines, as libass does. */
function breakLines(widths: readonly number[], space: number, available: number): number[][] {
  const lines: number[][] = [[]]
  const widthOf = (line: readonly number[]) => lineWidth(line, widths, space)

  widths.forEach((_, index) => {
    const line = lines.at(-1)!
    if (line.length && widthOf([...line, index]) > available) lines.push([index])
    else line.push(index)
  })

  for (let changed = true; changed; ) {
    changed = false
    for (let i = 0; i + 1 < lines.length; i++) {
      const upper = lines[i]!
      const lower = lines[i + 1]!
      if (upper.length < 2) continue
      const shorter = upper.slice(0, -1)
      const longer = [upper.at(-1)!, ...lower]
      const difference = Math.abs(widthOf(shorter) - widthOf(longer))
      if (difference < Math.abs(widthOf(upper) - widthOf(lower))) {
        lines[i] = shorter
        lines[i + 1] = longer
        changed = true
      }
    }
  }
  return lines
}

const lineWidth = (line: readonly number[], widths: readonly number[], space: number) =>
  line.reduce((sum, index) => sum + widths[index]!, 0) + space * Math.max(0, line.length - 1)

export function layoutCaption(
  texts: readonly string[],
  active: number,
  style: CaptionStyle,
  position: number | null,
  frame: Frame,
  measure: Measure,
): { lines: CaptionLine[]; box: Box } {
  const lineHeight = Math.round(frame.height * style.size)
  const em = lineHeight * style.css_font_scale
  const scaleOf = (index: number) =>
    style.animation === 'scale' && index === active ? style.scale_percent / 100 : 1

  const shown = texts.map((text) => {
    const clean = text.trim().replace(/\s+/g, ' ')
    return style.all_caps ? clean.toUpperCase() : clean
  })
  const widths = shown.map((text, i) => measure(style.font, style.bold, text) * em * scaleOf(i))
  const space = measure(style.font, style.bold, ' ') * em
  const available = frame.width - 2 * Math.round(frame.height * SIDE_MARGIN)

  const end = frame.height - Math.round(frame.height * (position ?? style.position))
  let bottom = end
  let widest = 0
  const lines = breakLines(widths, space, available)
    .reverse()
    .map((indexes): CaptionLine => {
      const width = lineWidth(indexes, widths, space)
      widest = Math.max(widest, width)
      let x = (frame.width - width) / 2
      const words = indexes.map((index) => {
        const word = {
          text: shown[index]!,
          position: index,
          x,
          width: widths[index]!,
          em: em * scaleOf(index),
          active: index === active,
        }
        x += word.width + space
        return word
      })
      // The largest word sets the height of a line, so its neighbours move up with it.
      const scale = Math.max(1, ...indexes.map(scaleOf))
      const baseline = bottom - DESCENT[style.font] * em * scale
      bottom -= lineHeight * scale
      return { words, baseline }
    })
    .reverse()

  const padding = BOX_PADDING * lineHeight
  return {
    lines,
    box: {
      x: (frame.width - widest) / 2 - padding,
      y: bottom - padding,
      width: widest + 2 * padding,
      height: end - bottom + 2 * padding,
    },
  }
}

/** Outline and shadow in pixels of the frame. */
export const strokePixels = (value: number, frame: Frame) =>
  (value * frame.height) / REFERENCE_HEIGHT

/** How much of a word is filled at `time`, 0..1. A short pause after a word counts along. */
export function karaokeFill(group: readonly TimedWord[], position: number, time: number): number {
  const word = group[position]!
  const next = group[position + 1]
  const gap = next ? next.start - word.end : 0
  const end = word.end + (gap > 0 && gap < 0.5 ? gap : 0)
  return Math.min(1, Math.max(0, (time - word.start) / Math.max(0.01, end - word.start)))
}
