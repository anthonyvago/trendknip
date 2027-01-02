/** What a viewer notices first, and the few steps in which the app shows a score. */
import type { Clip } from '../../api/clips'
import type { TimedWord } from './captions/layout'
import { lengthOf, toClip, type Timeline } from './clipTime'
import { commentsOf, type Placed } from './voice/layout'

/** Most people decide in this time whether they go on watching. */
export const OPENING_S = 3
/** The text on the screen stays this long, see branding/layout.ts. */
const TEXT_S = 4

/** The words that are heard in the first seconds, in the time of the clip. */
export const heardFirst = (words: readonly TimedWord[], seconds = OPENING_S) =>
  words.filter(({ start }) => start < seconds)

/** The first or the last seconds of the finished clip, so with an introduction. */
export function partOf(timeline: Timeline, which: 'first' | 'last'): [number, number] {
  const length = lengthOf(timeline)
  return which === 'first'
    ? [0, Math.min(OPENING_S, length)]
    : [Math.max(0, length - OPENING_S), length]
}

/** What the user's own voice does to the end: it lies over the point, or over the last seconds. */
export function voiceAtEnd(
  placed: readonly Placed[],
  timeline: Timeline,
  point: { start: number; end: number } | undefined,
): 'over_point' | 'over_end' | null {
  const comments = commentsOf(placed)
  if (point) {
    const middle = toClip(timeline, (point.start + point.end) / 2)
    if (comments.some(({ start, end }) => middle >= start && middle < end)) return 'over_point'
  }
  const [from] = partOf(timeline, 'last')
  return comments.some(({ end }) => end > from) ? 'over_end' : null
}

export const introOf = ({ voice }: Pick<Clip, 'voice'>) =>
  voice.parts.find(({ place }) => place === 'before')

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

export type Rating = 'strong' | 'good' | 'fair' | 'weak_start' | 'own' | 'made' | 'generated'

const STRONG = 75
const GOOD = 65

/**
 * A weak start counts for more than the number: that is where viewers leave. With an
 * introduction the clip starts with the user, whom the app does not judge.
 */
export function ratingOf(clip: Clip): Rating {
  const { score, provider, opening } = clip
  // Nobody judged a moment that the user chose, or a video that the app made.
  if (provider === 'own' || provider === 'made' || provider === 'generated') return provider
  if (opening.warnings.length && !introOf(clip)) return 'weak_start'
  return score >= STRONG ? 'strong' : score >= GOOD ? 'good' : 'fair'
}
