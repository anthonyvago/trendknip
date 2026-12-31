import { expect, it } from 'vitest'

import type { Pause } from '../../api/clips'
import { byWord, keepPause, pausesIn, removedPauses, secondsOf } from './pauses'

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
  expect(keepPause([5, 2], 3, true)).toEqual([2, 3, 5])
  expect(keepPause([2, 3], 3, true)).toEqual([2, 3])
  expect(keepPause([2, 3], 3, false)).toEqual([2])
})
