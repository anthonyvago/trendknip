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

describe('layoutCaption', () => {
  it('evens out two lines', () => {
    const style = makeStyle({ animation: 'none', css_font_scale: 1 })
    const words = ['aaaaaaaa', 'bbbbbb', 'ccccc', 'd']
    const { lines } = layoutCaption(words, 0, style, null, frame, measure)
    // The first two would fit on one line, but then the second line is much shorter.
    expect(lines.map((line) => line.words.map((word) => word.text))).toEqual([
      ['AAAAAAAA'],
      ['BBBBBB', 'CCCCC', 'D'],
    ])
  })

  it('stands on the chosen height and grows the spoken word', () => {
    const { lines, box } = layoutCaption(['a', 'b'], 1, makeStyle(), 0.5, frame, measure)
    const [plain, spoken] = lines[0]!.words
    expect(spoken!.em / plain!.em).toBeCloseTo(1.2)
    // One line, as tall as its largest word, that ends halfway the frame.
    const lineHeight = 0.05 * 1920
    expect(box.height).toBeCloseTo(lineHeight * 1.2 + 2 * 0.12 * lineHeight)
    expect(box.y + box.height).toBeCloseTo(960 + 0.12 * lineHeight)
  })
})

it('fills a word over its own time and a short pause after it', () => {
  const group = say(['a', 0, 1], ['b', 1.4, 2])
  expect(karaokeFill(group, 0, 0.7)).toBeCloseTo(0.5)
  expect(karaokeFill(group, 1, 1)).toBe(0)
  expect(karaokeFill(group, 1, 9)).toBe(1)
})
