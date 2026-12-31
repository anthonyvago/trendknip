import { expect, it } from 'vitest'

import { heardFirst, partOf, ratingOf, repeatsCaptions } from './opening'
import { makeClip, makeWords } from './testData'

const words = makeWords('Ik verloor alles in een middag en begon opnieuw'.split(' '))

it('hears the words that start in the first seconds', () => {
  expect(heardFirst(words).map(({ text }) => text)).toEqual(['Ik', 'verloor', 'alles'])
})

it('finds the first and last seconds, also around a pause that is cut out', () => {
  const timeline = { start: 10, end: 30, cuts: [{ start_s: 11, end_s: 13 }] }
  expect(partOf(timeline, 'first')).toEqual([10, 15])
  expect(partOf(timeline, 'last')).toEqual([27, 30])
  const short = { start: 10, end: 12, cuts: [] }
  expect(partOf(short, 'first')).toEqual([10, 12])
  expect(partOf(short, 'last')).toEqual([10, 12])
})

it('knows when a text on the screen only repeats the captions', () => {
  expect(repeatsCaptions('Ik verloor alles', words)).toBe(true)
  expect(repeatsCaptions('Van failliet naar miljoenen', words)).toBe(false)
  expect(repeatsCaptions('', words)).toBe(false)
})

it('puts a weak start above the number', () => {
  const opening = { text: '', warnings: ['filler' as const], better_start_word: null }
  expect(ratingOf(makeClip('a', { score: 90 }))).toBe('strong')
  expect(ratingOf(makeClip('a', { score: 60 }))).toBe('good')
  expect(ratingOf(makeClip('a', { score: 40 }))).toBe('fair')
  expect(ratingOf(makeClip('a', { score: 90, opening }))).toBe('weak_start')
  expect(ratingOf(makeClip('a', { score: 0, provider: 'own', opening }))).toBe('own')
})
