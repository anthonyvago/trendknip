/** Finding words by time, for trimming and for the transcript. */
import type { Clip, TranscriptWord } from '../../api/clips'
import type { TimedWord } from './captions/layout'
import { endsSentence } from './sentences'
import { toClip, type Timeline } from './clipTime'

export interface Range {
  start_word: number
  end_word: number
}

/** Position of the last word that starts at or before `time`, or -1. */
export function wordAt(words: readonly { start: number }[], time: number): number {
  let low = 0
  let high = words.length
  while (low < high) {
    const middle = (low + high) >> 1
    if (words[middle]!.start <= time) low = middle + 1
    else high = middle
  }
  return low - 1
}

/** The word whose start (or end) is closest to `time`. */
export function nearestWord(
  words: readonly TranscriptWord[],
  edge: 'start' | 'end',
  time: number,
): TranscriptWord | undefined {
  const at = wordAt(words, time)
  return words
    .slice(Math.max(0, at - 1), at + 2)
    .sort((a, b) => Math.abs(a[edge] - time) - Math.abs(b[edge] - time))[0]
}

const PARAGRAPH_WORDS = 40
const LONGEST_PARAGRAPH = 120

/** Cut a long text after a sentence, so it reads as paragraphs. */
export function paragraphs(words: readonly TranscriptWord[]) {
  const result: { offset: number; words: TranscriptWord[] }[] = []
  let current: TranscriptWord[] = []
  words.forEach((word, position) => {
    current.push(word)
    const ends = endsSentence(word.original) && current.length >= PARAGRAPH_WORDS
    if (ends || current.length >= LONGEST_PARAGRAPH || position === words.length - 1) {
      result.push({ offset: position + 1 - current.length, words: current })
      current = []
    }
  })
  return result
}

export const textOf = (word: TranscriptWord, edits: Clip['word_edits']) =>
  edits[word.index] ?? word.original

/** Correct a word. The original text again removes the correction; empty leaves the word out. */
export function correctWord(
  edits: Clip['word_edits'],
  word: TranscriptWord,
  text: string,
): Clip['word_edits'] {
  const next: Clip['word_edits'] = { ...edits, [word.index]: text.trim() }
  if (text.trim() === word.original.trim()) delete next[word.index]
  return next
}

/** The words of the captions, in the time of the clip. */
export const captionWords = (
  words: readonly TranscriptWord[],
  clip: Range & Pick<Clip, 'word_edits'>,
  timeline: Timeline,
): TimedWord[] =>
  words
    .filter((word) => word.index >= clip.start_word && word.index <= clip.end_word)
    .map((word) => ({
      ...word,
      text: textOf(word, clip.word_edits),
      start: toClip(timeline, word.start),
      end: toClip(timeline, word.end),
    }))
    .filter((word) => word.text.trim() !== '')

/**
 * Start and end in seconds. The backend adds a little air around the words, so its
 * own times are used for the range it knows.
 */
export function timesOf(clip: Clip, saved: Clip, words: readonly TranscriptWord[]) {
  const find = (index: number) => words.find((word) => word.index === index)
  const first = clip.start_word === saved.start_word ? undefined : find(clip.start_word)
  const last = clip.end_word === saved.end_word ? undefined : find(clip.end_word)
  return { start: first?.start ?? saved.start_s, end: last?.end ?? saved.end_s }
}

/** Move one edge to a word, keeping at least one word. */
export const moveEdge = (range: Range, edge: 'start' | 'end', index: number): Range =>
  edge === 'start'
    ? { start_word: Math.min(index, range.end_word), end_word: range.end_word }
    : { start_word: range.start_word, end_word: Math.max(index, range.start_word) }
