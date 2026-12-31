import { describe, expect, it } from 'vitest'

import { makeClip, makeWords } from './testData'
import {
  captionWords,
  correctWord,
  moveEdge,
  nearestWord,
  paragraphs,
  timesOf,
  wordAt,
} from './words'

const words = makeWords(['Dit', 'is', 'een', 'test.', 'Klaar'])

describe('words', () => {
  it('finds the word being spoken', () => {
    expect(wordAt(words, -1)).toBe(-1)
    expect(wordAt(words, 2.9)).toBe(2)
    expect(wordAt(words, 99)).toBe(4)
  })

  it('snaps to the nearest start or end', () => {
    expect(nearestWord(words, 'start', 1.6)?.index).toBe(2)
    expect(nearestWord(words, 'end', 1.6)?.index).toBe(1)
    expect(nearestWord(words, 'end', -5)?.index).toBe(0)
    expect(nearestWord([], 'start', 1)).toBeUndefined()
  })

  it('never lets the edges of a clip cross', () => {
    const range = { start_word: 1, end_word: 3 }
    expect(moveEdge(range, 'start', 4)).toEqual({ start_word: 3, end_word: 3 })
    expect(moveEdge(range, 'end', 0)).toEqual({ start_word: 1, end_word: 1 })
  })

  it('corrects, empties, and restores a word', () => {
    const corrected = correctWord({}, words[2]!, ' één ')
    expect(corrected).toEqual({ 2: 'één' })
    expect(correctWord(corrected, words[2]!, '')).toEqual({ 2: '' })
    expect(correctWord(corrected, words[2]!, 'een')).toEqual({})
  })

  it('leaves emptied words out of the captions', () => {
    const clip = makeClip('a', { start_word: 1, end_word: 3, word_edits: { 2: '', 3: 'proef.' } })
    const timeline = { start: 1, end: 4, cuts: [{ start_s: 1.9, end_s: 2.9 }] }
    // In the time of the clip, so without the cut before the last word.
    const shown = captionWords(words, clip, timeline)
    expect(shown.map((word) => word.text)).toEqual(['is', 'proef.'])
    expect(shown.map((word) => word.start)).toEqual([0, 1])
  })

  it('uses the saved times until the range changes', () => {
    const saved = makeClip('a', { start_word: 1, end_word: 2, start_s: 0.75, end_s: 3 })
    expect(timesOf(saved, saved, words)).toEqual({ start: 0.75, end: 3 })
    expect(timesOf({ ...saved, end_word: 3 }, saved, words)).toEqual({ start: 0.75, end: 3.8 })
  })

  it('cuts paragraphs after a sentence and keeps every word', () => {
    const long = makeWords(Array.from({ length: 200 }, (_, i) => (i % 9 === 8 ? 'einde.' : 'woord')))
    const pieces = paragraphs(long)
    expect(pieces[0]!.words.at(-1)!.text).toBe('einde.')
    expect(pieces.flatMap((piece) => piece.words)).toEqual(long)
    expect(pieces[1]!.offset).toBe(pieces[0]!.words.length)
  })
})
