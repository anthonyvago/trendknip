/** Marking a part of the whole transcript, as pure functions. */
import type { TranscriptWord } from '../../api/clips'
import type { Range } from './words'

const SENTENCE_END = /[.!?…]["'”’)]*$/

/**
 * Put one edge at a word. When there is no other edge yet, or it lies on the wrong
 * side, the part becomes the rest of the sentence: something to listen to right away.
 */
export function mark(
  words: readonly TranscriptWord[],
  range: Range | null,
  edge: 'start' | 'end',
  at: number,
): Range {
  if (edge === 'start') {
    if (range && range.end_word >= at) return { start_word: at, end_word: range.end_word }
    const end = words.findIndex((word, i) => i >= at && SENTENCE_END.test(word.original))
    return { start_word: at, end_word: end < 0 ? words.length - 1 : end }
  }
  if (range && range.start_word <= at) return { start_word: range.start_word, end_word: at }
  let start = at
  while (start > 0 && !SENTENCE_END.test(words[start - 1]!.original)) start -= 1
  return { start_word: start, end_word: at }
}

const plain = (text: string) =>
  text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[^\p{L}\p{N}]/gu, '')

/** The first place after `from` where these words are said, going round at the end. */
export function find(words: readonly TranscriptWord[], query: string, from: number): number | null {
  const wanted = query.split(/\s+/).map(plain).filter(Boolean)
  if (!wanted.length) return null
  const texts = words.map(({ original }) => plain(original))
  for (let step = 1; step <= texts.length; step++) {
    const at = (from + step + texts.length) % texts.length
    // While typing, the last word is often not finished.
    const matches = wanted.every((word, i) =>
      i === wanted.length - 1 ? texts[at + i]?.startsWith(word) : texts[at + i] === word,
    )
    if (matches) return at
  }
  return null
}
