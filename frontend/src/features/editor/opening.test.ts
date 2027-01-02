import { expect, it } from 'vitest'

import { heardFirst, partOf, ratingOf, repeatsCaptions, voiceAtEnd } from './opening'
import { makeClip, makeWords } from './testData'
import { placeVoice } from './voice/layout'

const words = makeWords('Ik verloor alles in een middag en begon opnieuw'.split(' '))

it('hears the words that start in the first seconds', () => {
  expect(heardFirst(words).map(({ text }) => text)).toEqual(['Ik', 'verloor', 'alles'])
})

const part = (place: 'before' | 'over', at_s: number, duration_s: number) => ({
  recording: 'r',
  place,
  at_s,
  duration_s,
  word_edits: {},
})

it('finds the first and last seconds of the finished clip', () => {
  const timeline = { start: 10, end: 30, cuts: [{ start_s: 11, end_s: 13 }], intro: 4 }
  expect(partOf(timeline, 'first')).toEqual([0, 3])
  expect(partOf(timeline, 'last')).toEqual([19, 22])
  const short = { start: 10, end: 12, cuts: [] }
  expect(partOf(short, 'first')).toEqual([0, 2])
  expect(partOf(short, 'last')).toEqual([0, 2])
})

it('hears a comment over the point or over the end', () => {
  const timeline = { start: 10, end: 30, cuts: [], intro: 2 }
  const point = { start: 20, end: 20.5 }
  const at = (at_s: number) => voiceAtEnd(placeVoice(timeline, [part('over', at_s, 3)]), timeline, point)
  expect(at(12)).toBeNull()
  expect(at(18)).toBe('over_point')
  expect(at(26)).toBe('over_end')
  // An introduction is no comment.
  expect(voiceAtEnd(placeVoice(timeline, [part('before', 0, 2)]), timeline, point)).toBeNull()
})

it('knows when a text on the screen only repeats the captions', () => {
  expect(repeatsCaptions('Ik verloor alles', words)).toBe(true)
  expect(repeatsCaptions('Van failliet naar miljoenen', words)).toBe(false)
  expect(repeatsCaptions('', words)).toBe(false)
})

it('puts a weak start above the number', () => {
  const opening = { text: '', warnings: ['filler' as const], better_start_word: null }
  expect(ratingOf(makeClip('a', { score: 90 }))).toBe('strong')
  expect(ratingOf(makeClip('a', { score: 65 }))).toBe('good')
  expect(ratingOf(makeClip('a', { score: 40 }))).toBe('fair')
  expect(ratingOf(makeClip('a', { score: 90, opening }))).toBe('weak_start')
  const voice = { parts: [part('before', 0, 2)], script: null }
  expect(ratingOf(makeClip('a', { score: 90, opening, voice }))).toBe('strong')
  expect(ratingOf(makeClip('a', { score: 0, provider: 'own', opening }))).toBe('own')
  expect(ratingOf(makeClip('a', { score: 0, provider: 'made' }))).toBe('made')
  expect(ratingOf(makeClip('a', { score: 0, provider: 'generated' }))).toBe('generated')
})
