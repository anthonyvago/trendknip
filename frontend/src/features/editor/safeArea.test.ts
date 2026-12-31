import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { captionsArea } from './captions/layout'
import { aboveFace, clearStyle, isCovered } from './safeArea'
import { makeStyle } from './testData'

interface Case {
  name: string
  captions: [number, number]
  faces: [number, number]
  up: number
}
const cases = JSON.parse(readFileSync('../backend/tests/data/safe_area.json', 'utf-8')) as Case[]

const measure = (_font: string, _bold: boolean, text: string) => text.length / 2
const frame = { width: 1080, height: 1920 }
const words = 'een twee drie vier vijf'
  .split(' ')
  .map((text, index) => ({ index, text, start: index, end: index + 0.9 }))
const plain = { faces: null, title: false }

describe('captions and the areas that apps cover', () => {
  it.each(cases)('goes above a face as the export does: $name', ({ captions, faces, up }) => {
    expect(aboveFace(...captions, faces)).toBeCloseTo(up)
  })

  it('moves a built-in style, and only in an upright clip', () => {
    const style = makeStyle({ position: 0.1 })
    const own = makeStyle({ position: 0.1, builtin: false })
    const covered = (shown: typeof style) =>
      isCovered(captionsArea(words, shown, null, frame, measure)!, frame)

    expect(covered(style)).toBe(true)
    expect(covered(clearStyle(style, words, frame, plain, measure))).toBe(false)
    expect(clearStyle(own, words, frame, plain, measure)).toBe(own)
    expect(clearStyle(style, words, { width: 1080, height: 1080 }, plain, measure)).toBe(style)
  })

  it('leaves the place above a face to a title', () => {
    const style = makeStyle()
    const faces: [number, number] = [0.42, 0.7]
    const place = (title: boolean) =>
      clearStyle(style, words, frame, { faces, title }, measure).position

    expect(place(false)).toBeGreaterThan(0.5)
    expect(place(true)).toBe(0.36)
  })
})
