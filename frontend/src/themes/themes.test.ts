import { describe, expect, it } from 'vitest'

import { contrastRatio, MIN_CONTRAST } from './contrast'
import { BUILTIN_THEMES } from './themes'

describe('built-in themes', () => {
  it.each(BUILTIN_THEMES.map((theme) => [theme.id, theme] as const))(
    '%s keeps text readable on every background',
    (_, { colors }) => {
      for (const token of ['text', 'muted', 'accent', 'good', 'bad'] as const) {
        expect(contrastRatio(colors[token], colors.bg), `${token} on bg`).toBeGreaterThanOrEqual(MIN_CONTRAST)
        expect(contrastRatio(colors[token], colors.surface), `${token} on surface`).toBeGreaterThanOrEqual(MIN_CONTRAST)
      }
      expect(contrastRatio(colors.onAccent, colors.accent)).toBeGreaterThanOrEqual(MIN_CONTRAST)
    },
  )
})

describe('contrastRatio', () => {
  it('matches the WCAG extremes', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21)
    expect(contrastRatio('#777777', '#777777')).toBe(1)
  })
})
