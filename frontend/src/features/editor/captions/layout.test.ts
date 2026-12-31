import { describe, expect, it } from 'vitest'

import { makeStyle } from '../testData'
import { captionAt, groupWords, karaokeFill, layoutCaption, type TimedWord } from './layout'

const say = (...words: [string, number, number][]): TimedWord[] =>
  words.map(([text, start, end], index) => ({ index, text, start, end }))
const texts = (groups: TimedWord[][]) => groups.map((group) => group.map((word) => word.text))
/** Every letter half an em wide. */
const measure = (_font: string, _bold: boolean, text: string) => text.length / 2
const frame = { width: 1080, height: 1920 }

describe('grouping, the same as captions.group_words in the backend', () => {
  it('breaks after a sentence, at a pause, and at the maximum', () => {
    expect(texts(groupWords(say(['Ja.', 0, 1], ['Dus', 1, 2], ['nu', 2, 3]), 4))).toEqual([
      ['Ja.'],
      ['Dus', 'nu'],
    ])
    expect(texts(groupWords(say(['a', 0, 1], ['b', 1.41, 2]), 4))).toEqual([['a'], ['b']])
    expect(texts(groupWords(say(['a', 0, 1], ['b', 1.3, 2], ['c', 2, 3]), 2))).toEqual([
      ['a', 'b'],
      ['c'],
    ])
  })

  it('knows a sentence can end with a quote', () => {
    expect(texts(groupWords(say(['nee!”', 0, 1], ['zei', 1, 2]), 4))).toEqual([['nee!”'], ['zei']])
  })
})

describe('captionAt', () => {
  const groups = groupWords(say(['a', 1, 2], ['b', 2.2, 3], ['c', 5, 6]), 4)

  it('keeps a word active until the next one starts', () => {
    expect(captionAt(groups, 0.5)).toBeNull()
    expect(captionAt(groups, 2.1)).toMatchObject({ active: 0 })
    expect(captionAt(groups, 2.2)).toMatchObject({ active: 1 })
    expect(captionAt(groups, 4)).toBeNull()
    expect(captionAt(groups, 5.5)?.group[0]?.text).toBe('c')
    expect(captionAt([], 1)).toBeNull()
  })
})

describe('a caption without length', () => {
  it('stays until it can be read, or until the next one', () => {
    const groups = groupWords(say(['Ja.', 1, 1], ['Nee.', 1.2, 1.2]), 4)
    expect(captionAt(groups, 1.1)?.group[0]?.text).toBe('Ja.')
    expect(captionAt(groups, 1.45)).toMatchObject({ end: 1.5, group: [{ text: 'Nee.' }] })
    expect(captionAt(groups, 1.5)).toBeNull()
  })
})

describe('layoutCaption', () => {
  const linesOf = (words: string[], active: number, style = makeStyle(), size = frame) =>
    layoutCaption(words, active, style, null, size, measure).lines.map((line) =>
      line.pieces.map((piece) => piece.text),
    )

  it('evens out two lines', () => {
    const style = makeStyle({ animation: 'none', css_font_scale: 1 })
    // The first two would fit on one line, but then the second line is much shorter.
    expect(linesOf(['aaaaaaaa', 'bbbbbb', 'ccccc', 'd'], 0, style)).toEqual([
      ['AAAAAAAA'],
      ['BBBBBB', 'CCCCC', 'D'],
    ])
  })

  it('keeps the same lines and baselines whichever word is spoken', () => {
    const style = makeStyle({ css_font_scale: 0.85 })
    for (let length = 3; length < 14; length++) {
      const words = ['aaaa', 'b'.repeat(length), 'cc', 'dddddd']
      const layouts = words.map((_, active) =>
        layoutCaption(words, active, style, null, frame, measure),
      )
      const shape = layouts.map(({ lines, box }) => ({
        lines: lines.map((line) => [line.baseline, ...line.pieces.map((piece) => piece.text)]),
        box,
      }))
      for (const other of shape) expect(other).toEqual(shape[0])
      for (const { lines } of layouts) {
        for (const { pieces } of lines) expect(pieces[0]!.x).toBeGreaterThanOrEqual(0.03 * 1920 - 1)
      }
    }
  })

  it('makes a caption with a long word smaller, and cuts a longer one', () => {
    const style = makeStyle({ animation: 'none', css_font_scale: 1 })
    const small = layoutCaption(['a'.repeat(25), 'b'], 0, style, null, frame, measure).lines
    expect(small.map((line) => line.pieces.map((piece) => piece.text.length))).toEqual([[25], [1]])
    expect(small[0]!.pieces[0]!.width).toBeCloseTo(1080 - 0.06 * 1920)
    const cut = layoutCaption(['a'.repeat(100)], 0, style, null, frame, measure).lines.flatMap(
      (line) => line.pieces,
    )
    expect(cut.map((piece) => piece.text).join('')).toBe('A'.repeat(100))
    expect(cut[0]!.em).toBeCloseTo(0.6 * 0.05 * 1920)
    expect(cut.at(-1)!.to).toBeCloseTo(1)
  })

  it('stands on the chosen height and grows the spoken word', () => {
    const { lines, box } = layoutCaption(['a', 'b'], 1, makeStyle(), 0.5, frame, measure)
    const [plain, spoken] = lines[0]!.pieces
    expect(spoken!.em / plain!.em).toBeCloseTo(1.2)
    const padding = 0.12 * 0.05 * 1920
    expect(box.y + box.height).toBeCloseTo(960 + padding)
  })

  it('stays inside the picture', () => {
    for (const position of [0, 1]) {
      const { box } = layoutCaption(['a', 'b'], 0, makeStyle(), position, frame, measure)
      expect(box.y).toBeGreaterThan(-0.01)
      expect(box.y + box.height).toBeLessThan(1920.01)
    }
  })

  it('draws text that runs to the left as whole lines', () => {
    const { lines, direction } = layoutCaption(
      ['שלום', 'עולם'], 0, makeStyle(), null, frame, measure)
    expect(direction).toBe('rtl')
    expect(lines.flatMap((line) => line.pieces)).toMatchObject([{ text: 'שלום עולם', active: false }])
    expect(layoutCaption(['Zeg', 'שלום'], 0, makeStyle(), null, frame, measure).direction).toBe('ltr')
    expect(layoutCaption(['Zeg'], 0, makeStyle(), null, frame, measure).direction).toBeNull()
  })
})

it('fills a word until the next one starts', () => {
  const group = say(['a', 0, 1], ['b', 1.4, 2])
  const caption = { group, active: 0, end: 2.4 }
  expect(karaokeFill(caption, 0, 0.7)).toBeCloseTo(0.5)
  expect(karaokeFill(caption, 1, 1)).toBe(0)
  expect(karaokeFill(caption, 1, 1.9)).toBeCloseTo(0.5)
  expect(karaokeFill(caption, 1, 9)).toBe(1)
})
