import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { captionsArea, type Box, type Frame } from '../captions/layout'
import { makeStyle } from '../testData'
import { placeLogo, placeTitle, type LogoLook } from './layout'

interface Case {
  frame: [number, number]
  look: LogoLook
  captions: Box | null
  place: Box | null
}
const cases = JSON.parse(readFileSync('../backend/tests/data/brand_cases.json', 'utf-8')) as Case[]

/** Every letter half an em wide. */
const measure = (_font: string, _bold: boolean, text: string) => text.length / 2
const frame: Frame = { width: 1080, height: 1920 }
const style = makeStyle({ css_font_scale: 0.6 })
const say = (sentence: string) =>
  sentence.split(' ').map((text, index) => ({ index, text, start: index, end: index + 0.9 }))

describe('placeLogo', () => {
  it.each(cases.map((item, index) => [index, item] as const))(
    'gives the same answer as the export, case %i',
    (_, { frame: [width, height], look, captions, place }) => {
      expect(placeLogo(look, { width, height }, captions)).toEqual(place)
    },
  )
})

describe('placeTitle', () => {
  const area = captionsArea(say('een twee drie vier'), style, null, frame, measure)!

  it('starts below the buttons of the apps', () => {
    const place = placeTitle('Een titel', style, frame, area, null, measure)!
    expect(place.words).toEqual(['Een', 'titel'])
    expect(1 - place.position).toBeGreaterThan(0.15)
    expect(1 - place.position).toBeLessThan(0.25)
  })

  it('goes below a logo that is in the way, and beside one that is not', () => {
    const top = 1 - placeTitle('Titel', style, frame, area, null, measure)!.position
    const small = { x: 60, y: 290, width: 100, height: 100 }
    const wide = { ...small, width: 800 }
    expect(1 - placeTitle('Titel', style, frame, area, small, measure)!.position).toBe(top)
    expect(1 - placeTitle('Titel', style, frame, area, wide, measure)!.position).toBeGreaterThan(top)
  })

  it('makes a long title smaller, and then cuts it', () => {
    const normal = placeTitle('Titel', style, frame, area, null, measure)!
    const long = placeTitle('woorden '.repeat(24), style, frame, area, null, measure)!
    expect(long.size).toBeLessThan(normal.size)
    expect(long.words).toHaveLength(24)
    const cut = placeTitle('woorden '.repeat(60), style, frame, area, null, measure)!
    expect(cut.words.at(-1)).toBe('woorden…')
    expect(placeTitle('w'.repeat(3000), style, frame, area, null, measure)!.words[0]).toMatch(/^w+…$/)
  })

  it('shows nothing without a text or without room', () => {
    expect(placeTitle('  ', style, frame, null, null, measure)).toBeNull()
    const everything = { x: 0, y: 0, width: 1080, height: 1920 }
    expect(placeTitle('Titel', style, frame, everything, null, measure)).toBeNull()
  })
})

it('counts every caption of the clip, and none without words', () => {
  const words = say('een twee drie vier een heel uitzonderlijk lange')
  const all = captionsArea(words, style, null, frame, measure)!
  const first = captionsArea(words.slice(0, 4), style, null, frame, measure)!
  expect(all.width).toBeGreaterThan(first.width)
  expect(captionsArea([], style, null, frame, measure)).toBeNull()
})
