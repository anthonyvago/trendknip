import { expect, it } from 'vitest'

import type { Filler, Pause } from '../../api/clips'
import {
  byWord,
  joinCuts,
  keepWord,
  pausesIn,
  removedFillers,
  removedPauses,
  secondsOf,
  withoutFillers,
} from './pauses'

const pause = (word: number, long: boolean, start_s = word): Pause => ({
  word,
  long,
  start_s,
  end_s: start_s + (long ? 0.9 : 0.4),
})
const all = [pause(1, true), pause(2, false), pause(3, true), pause(3, true, 3.95), pause(5, true)]
const range = { start_word: 1, end_word: 4 }
const words = (pauses: Pause[]) => pauses.map(({ word }) => word)

it('takes the pauses between the words of the clip, by strength', () => {
  expect(words(pausesIn(all, range, 'keep'))).toEqual([])
  expect(words(pausesIn(all, range, 'long'))).toEqual([3, 3])
  expect(words(pausesIn(all, range, 'all'))).toEqual([2, 3, 3])
})

it('leaves out the ones the user keeps', () => {
  expect(words(removedPauses(all, range, { pauses: 'all', kept_pauses: [3] }))).toEqual([2])
  expect(secondsOf(removedPauses(all, range, { pauses: 'all', kept_pauses: [2] }))).toBeCloseTo(1.8)
})

it('makes one choice of two pauses before the same word', () => {
  expect(byWord(pausesIn(all, range, 'all')).map(({ word, pauses }) => [word, pauses.length])).toEqual(
    [
      [2, 1],
      [3, 2],
    ],
  )
  expect(keepWord([5, 2], 3, true)).toEqual([2, 3, 5])
  expect(keepWord([2, 3], 3, true)).toEqual([2, 3])
  expect(keepWord([2, 3], 3, false)).toEqual([2])
})

it('cuts filler words that were not kept, inside the clip', () => {
  const filler = (word: number, last_word = word): Filler => ({
    word,
    last_word,
    text: 'eh',
    start_s: word,
    end_s: last_word + 0.5,
  })
  const found = [filler(1), filler(2, 3), filler(4)]
  const cut = (choice: { cut_fillers: boolean; kept_fillers: number[] }) =>
    removedFillers(found, range, choice).map(({ word }) => word)

  expect(cut({ cut_fillers: false, kept_fillers: [] })).toEqual([])
  expect(cut({ cut_fillers: true, kept_fillers: [] })).toEqual([2])
  expect(cut({ cut_fillers: true, kept_fillers: [2] })).toEqual([])
  expect(withoutFillers({ 1: 'x' }, [filler(2, 3)])).toEqual({ 1: 'x', 2: '', 3: '' })
})

it('makes one cut of cuts that overlap', () => {
  const cuts = [[4, 5], [1, 2], [1.5, 3], [3.02, 3.5]].map(([a, b]) => ({ start_s: a!, end_s: b! }))
  expect(joinCuts(cuts)).toEqual([
    { start_s: 1, end_s: 3.5 },
    { start_s: 4, end_s: 5 },
  ])
})
