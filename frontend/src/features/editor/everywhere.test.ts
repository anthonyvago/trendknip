import { expect, it } from 'vitest'

import type { Clip, TranscriptWord } from '../../api/clips'
import { findEverywhere } from './everywhere'

const wordsOf = (text: string): TranscriptWord[] =>
  text.split(' ').map((word, index) => ({ index, text: word, original: word, start: 0, end: 0 }))
const clip = (id: string, start_word: number, end_word: number, word_edits = {}) =>
  ({ id, start_word, end_word, word_edits }) as Clip

function correct(text: string, index: number, after: string, clips?: Clip[]) {
  const words = wordsOf(text)
  const all = clips ?? [clip('a', 0, words.length - 1)]
  const before = all[0]!.word_edits[index] ?? words[index]!.original
  return findEverywhere({ clipId: 'a', index, before, after }, words, all)
}
const edits = (found: ReturnType<typeof correct>) => found?.changes[0]?.edits.word_edits

it('keeps the punctuation of every place', () => {
  const found = correct('Toen kwam Samera binnen. “Samera!” zei Samera, dus.', 2, 'Samira')
  expect(edits(found)).toEqual({ 4: '“Samira!”', 6: 'Samira,' })
  expect(found).toMatchObject({ here: 2, otherClips: 0 })
})

it('gives a name its capital everywhere, and leaves other words their own', () => {
  // The user added the capital.
  expect(edits(correct('bij jansen en Jansen of jansen', 1, 'Jansen'))).toEqual({ 5: 'Jansen' })
  // A capital in the middle of a sentence is a name.
  expect(edits(correct('bij Samera en samera', 1, 'Samira'))).toEqual({ 3: 'Samira' })
  // At the start of a sentence it says nothing.
  expect(edits(correct('Broot is broot. Broot smaakt.', 0, 'Brood'))).toEqual({
    2: 'brood.',
    3: 'Brood',
  })
})

it('does not offer what is probably wrong elsewhere', () => {
  expect(correct('dat is dat', 0, 'dit')).toBeNull() // a small word
  expect(correct('Bakker en Bakker', 0, 'bakker')).toBeNull() // may start a sentence
  expect(correct('samen samen', 0, '')).toBeNull() // left out on purpose, here
  expect(correct('samen samen', 0, 'samen,')).toBeNull() // only punctuation
  expect(correct('samen gaan', 0, 'samem')).toBeNull() // nowhere else
  expect(correct('bakkerij bakker', 1, 'bikker')).toBeNull() // not a part of a longer word
})

it('takes along short names, and several words', () => {
  expect(edits(correct('met ai en ai', 1, 'AI'))).toEqual({ 3: 'AI' })
  expect(edits(correct('bij trendknip en trendknip.', 1, 'Trend Knip'))).toEqual({
    3: 'Trend Knip.',
  })
})

it('counts other clips, only within their range, and keeps their other corrections', () => {
  const found = correct('van Samera of Samera en Samera of Samera', 1, 'Samira', [
    clip('a', 0, 1),
    clip('b', 0, 4, { 0: 'Van' }), // the same moment is in two clips
    clip('c', 5, 6),
    clip('d', 6, 6),
  ])
  expect(found).toMatchObject({ here: 0, otherClips: 2 })
  expect(found!.changes).toEqual([
    { clipId: 'b', edits: { word_edits: { 0: 'Van', 1: 'Samira', 3: 'Samira' } } },
    { clipId: 'c', edits: { word_edits: { 5: 'Samira' } } },
  ])
})

it('reaches places that an earlier correction changed', () => {
  const found = correct('van Samera of Samera', 1, 'Samirah', [
    clip('a', 0, 3, { 1: 'Samira', 3: 'Samira' }),
  ])
  expect(edits(found)).toEqual({ 1: 'Samira', 3: 'Samirah' })
})
