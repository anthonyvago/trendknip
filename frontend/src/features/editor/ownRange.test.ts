import { expect, it } from 'vitest'

import { find, mark } from './ownRange'
import { makeWords } from './testData'

const words = makeWords('Eerst dit. Dan komt het beste deel. En klaar nu'.split(' '))

it('starts with the rest of the sentence', () => {
  expect(mark(words, null, 'start', 3)).toEqual({ start_word: 3, end_word: 6 })
  expect(mark(words, null, 'end', 4)).toEqual({ start_word: 2, end_word: 4 })
  // Without a last full stop the part runs to the end.
  expect(mark(words, null, 'start', 8)).toEqual({ start_word: 8, end_word: 9 })
})

it('keeps the other edge, unless it is on the wrong side', () => {
  const range = { start_word: 2, end_word: 6 }
  expect(mark(words, range, 'end', 9)).toEqual({ start_word: 2, end_word: 9 })
  expect(mark(words, range, 'start', 4)).toEqual({ start_word: 4, end_word: 6 })
  expect(mark(words, range, 'start', 7)).toEqual({ start_word: 7, end_word: 9 })
  expect(mark(words, range, 'end', 1)).toEqual({ start_word: 0, end_word: 1 })
})

it('finds words in the text, one place after the other', () => {
  expect(find(words, 'het bes', -1)).toBe(4)
  expect(find(words, 'd', -1)).toBe(1)
  expect(find(words, 'd', 1)).toBe(2)
  expect(find(words, 'dit', 5)).toBe(1)
  expect(find(words, 'dit dan', -1)).toBe(1)
  expect(find(words, 'nooit', -1)).toBeNull()
  expect(find(words, ' . ', -1)).toBeNull()
})
