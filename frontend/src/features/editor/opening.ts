/** What a viewer notices first, and the few steps in which the app shows a score. */
import type { Clip } from '../../api/clips'
import type { TimedWord } from './captions/layout'
import { lengthOf, toSource, type Timeline } from './clipTime'

/** Most people decide in this time whether they go on watching. */
export const OPENING_S = 3
/** The text on the screen stays this long, see branding/layout.ts. */
const TEXT_S = 4

/** The words that are heard in the first seconds, in the time of the clip. */
export const heardFirst = (words: readonly TimedWord[], seconds = OPENING_S) =>
  words.filter(({ start }) => start < seconds)

/** Start and end in the source of the first or the last seconds of a clip. */
export function partOf(timeline: Timeline, which: 'first' | 'last'): [number, number] {
  const length = lengthOf(timeline)
  return which === 'first'
    ? [timeline.start, length > OPENING_S ? toSource(timeline, OPENING_S) : timeline.end]
    : [length > OPENING_S ? toSource(timeline, length - OPENING_S) : timeline.start, timeline.end]
}

const letters = (text: string) =>
  text
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean)

/** Whether a text for the screen only repeats what the captions already show at that moment. */
export function repeatsCaptions(text: string, words: readonly TimedWord[]): boolean {
  const shown = letters(text)
  const heard = new Set(heardFirst(words, TEXT_S).flatMap((word) => letters(word.text)))
  return shown.length > 0 && shown.filter((word) => heard.has(word)).length > shown.length / 2
}

export type Rating = 'strong' | 'good' | 'fair' | 'weak_start' | 'own'

const STRONG = 75
const GOOD = 60

/** A weak start counts for more than the number: that is where viewers leave. */
export function ratingOf({ score, provider, opening }: Clip): Rating {
  if (provider === 'own') return 'own'
  if (opening.warnings.length) return 'weak_start'
  return score >= STRONG ? 'strong' : score >= GOOD ? 'good' : 'fair'
}
