/**
 * Lays out captions by the same rules as `pipeline/caption_layout.py` in the export,
 * so the preview shows the same lines in the same place (SPECIFICATION.md, 8.2). The
 * rules are in docs/API.md; change the three together. `e2e/captions.spec.ts`
 * compares both.
 */
import type { CaptionStyle } from '../../../api/clips'

export interface TimedWord {
  index: number
  text: string
  start: number
  end: number
  /** Set for the user's own voice. A caption never holds words of two speakers. */
  speaker?: string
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
export const SIDE_MARGIN = 0.03
/** Room around the text in the background box, as a fraction of the line height. */
export const BOX_PADDING = 0.12
/** Whisper often gives a short word no length, but a caption stays at least this long. */
const MIN_CAPTION_S = 0.3
/** A long word makes its caption smaller, down to this part of the style, and is cut then. */
const MIN_SIZE = 0.6
/** Guessed widths for characters the caption fonts lack, as a fraction of the line height. */
const OTHER_WIDTH = 0.5
const WIDE_WIDTH = 0.95
/** Lines are evened out only for a visible difference, in pixels. */
const EVEN_ENOUGH = 0.5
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
      (word.speaker !== last.speaker ||
        word.start - last.end > MAX_GAP_S ||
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
  /** When it disappears, if that is not when its last word ends. */
  end?: number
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
  if (!group || time < group[0]!.start) return null
  const last = group.at(-1)!
  const next = groups[low + 1]?.[0]?.start ?? Infinity
  const end = Math.min(next, Math.max(last.end, last.start + MIN_CAPTION_S))
  if (time >= end) return null
  return { group, active: group.filter((word) => word.start <= time).length - 1, end }
}

/** A word on a line, or a part of one. */
export interface PlacedPiece {
  text: string
  /** Position of its word in the group. */
  position: number
  x: number
  width: number
  /** Font size in pixels. */
  em: number
  active: boolean
  /** Which part of the word it is, 0..1, for filling it over time. */
  from: number
  to: number
}

export interface CaptionLine {
  pieces: PlacedPiece[]
  baseline: number
}

export interface Box {
  x: number
  y: number
  width: number
  height: number
}

interface Piece {
  text: string
  position: number
  /** By the rule, in pixels, without growing. */
  width: number
  from: number
  to: number
}

const NO_WIDTH = /[\p{Mn}\p{Me}\p{Cf}]/u
const RIGHT_TO_LEFT =
  /[\p{Script=Hebrew}\p{Script=Arabic}\p{Script=Syriac}\p{Script=Thaana}\p{Script=Nko}]/u

const isLatin = (code: number) =>
  code < 0x250 || (code >= 0x1e00 && code < 0x1f00) || (code >= 0x2000 && code < 0x20d0)

/**
 * The width in em that decides where lines break. Other characters than Latin come from a
 * font of the computer, so the preview and the export count with the same guess.
 */
function ruleWidth(
  text: string,
  lineHeight: number,
  measureLatin: (text: string) => number,
): number {
  let latin = ''
  let other = 0
  for (const char of text) {
    const code = char.codePointAt(0)!
    if (NO_WIDTH.test(char)) continue
    if (code >= 0x2e80) other += WIDE_WIDTH
    else if (isLatin(code)) latin += char
    else other += OTHER_WIDTH
  }
  return (latin ? measureLatin(latin) : 0) + other * lineHeight
}

/** Cut a word that is too long, as late as possible. */
function cut(text: string, available: number, widthOf: (text: string) => number): string[] {
  if (widthOf(text) <= available + 1e-6) return [text]
  const chunks = ['']
  for (const char of text) {
    const current = chunks.at(-1)!
    // An accent or the second half of a joined emoji stays with what is before it.
    const joined = NO_WIDTH.test(char) || current.endsWith('\u200d')
    if (current && !joined && widthOf(current + char) > available) chunks.push(char)
    else chunks[chunks.length - 1] = current + char
  }
  return chunks
}

/** The most room a line takes: while its longest word is the spoken one. */
function lineWidth(line: readonly Piece[], space: number, grow: number): number {
  const words = new Map<number, number>()
  for (const { position, width } of line) words.set(position, (words.get(position) ?? 0) + width)
  const widths = [...words.values()]
  const total = widths.reduce((sum, width) => sum + width, 0)
  return total + space * (line.length - 1) + (grow - 1) * Math.max(0, ...widths)
}

/** Fill lines from the top, then even out neighbouring ones. */
function breakLines(
  pieces: readonly Piece[],
  space: number,
  grow: number,
  available: number,
): Piece[][] {
  const lines: Piece[][] = [[]]
  const widthOf = (line: readonly Piece[]) => lineWidth(line, space, grow)
  for (const piece of pieces) {
    const line = lines.at(-1)!
    if (line.length && widthOf([...line, piece]) > available) lines.push([piece])
    else line.push(piece)
  }

  for (let changed = true; changed; ) {
    changed = false
    for (let i = 0; i + 1 < lines.length; i++) {
      const upper = lines[i]!
      const lower = lines[i + 1]!
      if (upper.length < 2) continue
      const shorter = upper.slice(0, -1)
      const longer = [upper.at(-1)!, ...lower]
      const before = Math.abs(widthOf(upper) - widthOf(lower))
      const after = Math.abs(widthOf(shorter) - widthOf(longer))
      if (widthOf(longer) <= available && after < before - EVEN_ENOUGH) {
        lines[i] = shorter
        lines[i + 1] = longer
        changed = true
      }
    }
  }
  return lines
}

export interface CaptionLayout {
  lines: CaptionLine[]
  /** In pixels, without the growing of the spoken word. */
  lineHeight: number
  box: Box
  /** Set when the caption has no effects per word, because its script runs to the left. */
  direction: 'ltr' | 'rtl' | null
}

/**
 * The lines are chosen once per caption, with room for the largest word, so nothing
 * jumps while the words are spoken one by one.
 */
export function layoutCaption(
  texts: readonly string[],
  active: number,
  style: CaptionStyle,
  position: number | null,
  frame: Frame,
  measure: Measure,
): CaptionLayout {
  const shown = texts.map((text) => {
    const clean = text.trim().replace(/\s+/g, ' ')
    return style.all_caps ? clean.toUpperCase() : clean
  })
  const whole = shown.join(' ')
  const direction = RIGHT_TO_LEFT.test(whole)
    ? RIGHT_TO_LEFT.test(whole.match(/\p{L}/u)?.[0] ?? '')
      ? 'rtl'
      : 'ltr'
    : null
  const grow = style.animation === 'scale' && !direction ? style.scale_percent / 100 : 1
  const measured = (text: string) => measure(style.font, style.bold, text)
  const widthOf = (text: string) => ruleWidth(text, 1 / style.css_font_scale, measured)

  const available = frame.width - 2 * (style.side_margin ?? SIDE_MARGIN) * frame.height
  const words = shown.map((text) => text.split(' ').filter(Boolean))
  let em = frame.height * style.size * style.css_font_scale
  const longest = Math.max(0, ...words.flat().map(widthOf)) * em * grow
  if (longest > available) em *= Math.max(MIN_SIZE, available / longest)

  const pieces = words.flatMap((parts, index): Piece[] => {
    const total = parts.reduce((sum, part) => sum + widthOf(part), 0) || 1
    let done = 0
    return parts
      .flatMap((part) => cut(part, available / grow / em, widthOf))
      .map((text) => {
        const from = done / total
        done += widthOf(text)
        return { text, position: index, width: widthOf(text) * em, from, to: done / total }
      })
  })
  const lines = breakLines(pieces, widthOf(' ') * em, grow, available)

  const descent = DESCENT[style.font]
  const lineHeight = em / style.css_font_scale
  const above = (lineHeight - descent * em) * (grow - 1)
  const block = lines.length * lineHeight + above
  const padding = BOX_PADDING * lineHeight
  const room = Math.max(strokePixels(style.outline_width, frame), padding)
  // Inside the picture, also when the position is at its very edge.
  const wanted = frame.height * (1 - (position ?? style.position))
  const bottom = Math.min(Math.max(wanted, block + room), frame.height - room)
  const widest = Math.max(0, ...lines.map((line) => lineWidth(line, widthOf(' ') * em, grow)))

  const place = (line: Piece[], index: number): CaptionLine => ({
    pieces: placePieces(direction ? [joined(line)] : line),
    baseline: bottom - (lines.length - 1 - index) * lineHeight - descent * em,
  })
  const placePieces = (line: Piece[]): PlacedPiece[] => {
    // The real widths, also of characters from another font.
    const space = measured(' ') * em
    const placed = line.map((piece) => {
      const size = piece.position === active ? em * grow : em
      return { ...piece, em: size, width: measured(piece.text) * size, active: piece.position === active }
    })
    const total = placed.reduce((sum, { width }) => sum + width, space * (line.length - 1))
    let x = (frame.width - total) / 2
    return placed.map((piece) => {
      const at = x
      x += piece.width + space
      return { ...piece, x: at }
    })
  }

  return {
    lines: lines.map(place),
    lineHeight,
    box: {
      x: (frame.width - widest) / 2 - padding,
      y: bottom - block - padding,
      width: widest + 2 * padding,
      height: block + 2 * padding,
    },
    direction,
  }
}

/** The part of the picture that the captions of a clip use, outline included. */
export function captionsArea(
  words: readonly TimedWord[],
  style: CaptionStyle,
  position: number | null,
  frame: Frame,
  measure: Measure,
): Box | null {
  const boxes = groupWords(words, style.words_per_line).map((group) => {
    const texts = group.map((word) => word.text)
    const { box, lineHeight } = layoutCaption(texts, 0, style, position, frame, measure)
    const extra = Math.max(0, strokePixels(style.outline_width, frame) - BOX_PADDING * lineHeight)
    return {
      left: box.x - extra,
      top: box.y - extra,
      right: box.x + box.width + extra,
      bottom: box.y + box.height + extra,
    }
  })
  if (!boxes.length) return null
  const x = Math.min(...boxes.map(({ left }) => left))
  const y = Math.min(...boxes.map(({ top }) => top))
  return {
    x,
    y,
    width: Math.max(...boxes.map(({ right }) => right)) - x,
    height: Math.max(...boxes.map(({ bottom }) => bottom)) - y,
  }
}

/** A line as one text: only then does the browser put the words in the right order. */
const joined = (line: Piece[]): Piece => ({
  ...line[0]!,
  position: -1,
  text: line.map(({ text }) => text).join(' '),
})

/** Outline and shadow in pixels of the frame. */
export const strokePixels = (value: number, frame: Frame) =>
  (value * frame.height) / REFERENCE_HEIGHT

/** How much of a word is filled at `time`, 0..1: until the next word starts. */
export function karaokeFill({ group, end }: Caption, position: number, time: number): number {
  const word = group[position]
  if (!word) return 0
  const until = group[position + 1]?.start ?? end ?? word.end
  return Math.min(1, Math.max(0, (time - word.start) / Math.max(0.01, until - word.start)))
}
