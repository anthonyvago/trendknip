/**
 * Places the logo and the title by the same rules as `pipeline/brand_layout.py` in the
 * export (SPECIFICATION.md, 8.5). The rules are in docs/API.md; change the three
 * together. `backend/tests/data/brand_cases.json` holds both to the same answers.
 */
import type { CaptionStyle } from '../../../api/clips'
import {
  groupWords,
  layoutCaption,
  strokePixels,
  type Box,
  type Frame,
  type Measure,
  type TimedWord,
} from '../captions/layout'

export type Corner = 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'

export interface LogoLook {
  /** Pixels of the picture itself. */
  width: number
  height: number
  /** Longest side and distance to the free area, as fractions of the short side. */
  size: number
  margin: number
  corner: Corner
}

export interface TitlePlace {
  words: string[]
  /** As for a caption: fractions of the frame height, the bottom of the last line. */
  size: number
  position: number
}

/** A title that only belongs to the start of a clip stays this long. */
export const TITLE_START_S = 4

/** Where apps put their own buttons over an upright video, as fractions of the frame. */
const UPRIGHT = { top: 0.15, bottom: 0.35, left: 0.06, right: 0.18 }
const PLAIN = { top: 0, bottom: 0, left: 0, right: 0 }

/** Fractions of the short side of the frame. */
const GAP = 0.02
const EDGE = 0.03
/** A logo that would have to be smaller than this is left out. */
const MIN_LOGO = 0.03

const TITLE_LINES = 3
const TITLE_SIZES = [1, 0.9, 0.8, 0.7, 0.6]
const TITLE_SCALE = 0.8
const MIN_TITLE = 0.03
const MAX_TITLE = 0.07
/** Room around the text of a caption, as a fraction of the line height. */
const BOX_PADDING = 0.12

export const safeArea = (frame: Frame) => (frame.height > frame.width ? UPRIGHT : PLAIN)

const shortSide = (frame: Frame) => Math.min(frame.width, frame.height)
const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high)

/** Colours of a video come in blocks of two pixels, so anything else would shift. */
const even = (value: number, least = 2) => Math.max(least, 2 * Math.floor(value / 2 + 0.5))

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

export function placeLogo(look: LogoLook, frame: Frame, captions: Box | null): Box | null {
  const { width, height } = frame
  const short = shortSide(frame)
  const safe = safeArea(frame)
  const [gap, edge, margin] = [GAP * short, EDGE * short, look.margin * short]
  const [vertical, horizontal] = look.corner.split('-')

  const rectangle = (side: number, at?: number): Box => {
    const scale = side / Math.max(look.width, look.height)
    const w = even(look.width * scale)
    const h = even(look.height * scale)
    const left =
      horizontal === 'right' ? width - safe.right * width - margin - w : safe.left * width + margin
    const top =
      at ??
      (vertical === 'bottom'
        ? height - safe.bottom * height - margin - h
        : safe.top * height + margin)
    // Inside the picture, also with a large size and margin.
    return {
      x: even(clamp(left, 0, width - w), 0),
      y: even(clamp(top, 0, height - h), 0),
      width: w,
      height: h,
    }
  }

  const side = look.size * short
  const box = rectangle(side)
  if (!captions || !touch(box, captions, gap)) return box

  const above = captions.y - gap - box.height
  const below = captions.y + captions.height + gap
  const outside = (y: number) =>
    y < safe.top * height || y > height - safe.bottom * height - box.height ? 1 : 0
  const [best] = [above, below]
    .filter((y) => y >= edge && y <= height - edge - box.height)
    .sort((a, b) => outside(a) - outside(b) || Math.abs(a - box.y) - Math.abs(b - box.y))
  if (best !== undefined) return rectangle(side, best)

  const roomAbove = captions.y - gap - edge
  const roomBelow = height - edge - below
  const smaller = (side * Math.max(roomAbove, roomBelow)) / box.height
  if (smaller < MIN_LOGO * short) return null
  // A pixel less, because sizes are rounded.
  return rectangle(smaller * 0.98, roomAbove >= roomBelow ? edge : below)
}

/**
 * At the top, beside the logo if it fits there, or in the first place below it with room.
 * A long title gets up to three lines, then smaller letters, and then it is cut.
 */
export function placeTitle(
  text: string,
  style: CaptionStyle,
  frame: Frame,
  captions: Box | null,
  logo: Box | null,
  measure: Measure,
): TitlePlace | null {
  const { height } = frame
  const words = text.split(/\s+/).filter(Boolean)
  if (!words.length) return null
  const normal = clamp(style.size * TITLE_SCALE, MIN_TITLE, MAX_TITLE)

  const fit = (shown: string[], size: number, [top, bottom]: Row): TitlePlace | null => {
    const still = titleStyle(style, size)
    const { lines, box, lineHeight } = layoutCaption(shown, -1, still, 0, frame, measure)
    const padding = BOX_PADDING * lineHeight
    const room = Math.max(strokePixels(style.outline_width, frame), padding)
    const block = box.height - 2 * padding
    if (lines.length > TITLE_LINES || block + 2 * room > bottom - top) return null
    const shape = { x: box.x, y: top, width: box.width, height: block + 2 * room }
    if (logo && touch(shape, logo, GAP * shortSide(frame))) return null
    return { words: shown, size, position: 1 - (top + room + block) / height }
  }

  for (const row of freeRows(frame, captions ? [captions] : [])) {
    const place = fit(words, normal, row)
    if (place) return place
  }
  const rows = freeRows(
    frame,
    [captions, logo].filter((box) => box !== null),
  )
  for (const row of rows) {
    for (const part of TITLE_SIZES) {
      const place = fit(words, normal * part, row)
      if (place) return place
    }
  }
  const smallest = normal * TITLE_SIZES.at(-1)!
  for (const row of rows) {
    const place = longest(words, (shown) => fit(shown, smallest, row))
    if (place) return place
  }
  return null
}

/** The title is a caption that does not move. */
export const titleStyle = (style: CaptionStyle, size: number): CaptionStyle => ({
  ...style,
  size,
  animation: 'none',
})

/** As many words as fit, with an ellipsis. If not even one does, as many letters. */
function longest(
  words: readonly string[],
  fit: (shown: string[]) => TitlePlace | null,
): TitlePlace | null {
  const letters = [...words[0]!]
  return (
    most(words.length, (count) => fit([...words.slice(0, count - 1), `${words[count - 1]}…`])) ??
    most(letters.length, (count) => fit([`${letters.slice(0, count).join('')}…`]))
  )
}

/** The answer for the highest count that fits, found by halving. */
function most(limit: number, fit: (count: number) => TitlePlace | null): TitlePlace | null {
  let best: TitlePlace | null = null
  let low = 1
  let high = limit
  while (low <= high) {
    const count = Math.floor((low + high) / 2)
    const place = fit(count)
    if (place) {
      best = place
      low = count + 1
    } else high = count - 1
  }
  return best
}

type Row = [top: number, bottom: number]

/** From top to bottom, where nothing else is. A title can be as wide as the frame. */
function freeRows(frame: Frame, taken: Box[]): Row[] {
  const safe = safeArea(frame)
  const gap = GAP * shortSide(frame)
  const edge = EDGE * shortSide(frame)
  const rows: Row[] = []
  let top = Math.max(safe.top * frame.height, edge)
  const end = frame.height - Math.max(safe.bottom * frame.height, edge)
  for (const box of [...taken].sort((a, b) => a.y - b.y)) {
    if (box.y - gap > top) rows.push([top, Math.min(box.y - gap, end)])
    top = Math.max(top, box.y + box.height + gap)
  }
  if (end > top) rows.push([top, end])
  return rows
}

const touch = (a: Box, b: Box, gap: number) =>
  a.x < b.x + b.width + gap &&
  b.x < a.x + a.width + gap &&
  a.y < b.y + b.height + gap &&
  b.y < a.y + a.height + gap
