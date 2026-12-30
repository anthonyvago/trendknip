import { beforeEach, describe, expect, it } from 'vitest'

import { rememberedTheme, rememberTheme } from './cache'
import { contrastRatio, contrastWarnings, lowestContrast, MIN_CONTRAST, suggestColor } from './contrast'
import { hexToOklch, oklchToHex } from './oklch'
import { applyTheme, BUILTIN_THEMES, DEFAULT_DARK, DEFAULT_LIGHT, selectTheme, type Theme } from './themes'

/** The same "random" colours on every run, so a failure can be repeated. */
function colors(count: number, seed = 7): string[] {
  let state = seed
  return Array.from({ length: count }, () => {
    state = (state * 48271) % 2147483647
    return `#${(state % 0x1000000).toString(16).padStart(6, '0').toUpperCase()}`
  })
}

const greys = Array.from({ length: 256 }, (_, value) => `#${value.toString(16).padStart(2, '0').repeat(3)}`)

describe('contrast', () => {
  it('matches the WCAG extremes', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21)
    expect(contrastRatio('#777777', '#777777')).toBe(1)
  })

  it.each(BUILTIN_THEMES.map((theme) => [theme.id, theme] as const))('%s is readable', (_, theme) => {
    expect(contrastWarnings(theme.colors)).toEqual([])
  })

  it('names the hardest background and the measured value', () => {
    const warnings = contrastWarnings({ ...DEFAULT_LIGHT.colors, muted: '#8A98A8' })
    expect(warnings).toHaveLength(1)
    expect(warnings[0]).toMatchObject({ token: 'muted', on: 'bg' })
    expect(warnings[0]!.ratio).toBeCloseTo(contrastRatio('#8A98A8', DEFAULT_LIGHT.colors.bg))
  })

  it('checks text on the accent colour', () => {
    const [warning] = contrastWarnings({ ...DEFAULT_DARK.colors, onAccent: '#FFFFFF' })
    expect(warning).toMatchObject({ token: 'onAccent', on: 'accent' })
    expect(contrastRatio(warning!.suggestion!, DEFAULT_DARK.colors.accent)).toBeGreaterThanOrEqual(MIN_CONTRAST)
  })
})

describe('OKLCH', () => {
  it('returns every colour unchanged', () => {
    for (const color of [...colors(500), '#000000', '#FFFFFF', '#FF0000', '#00FF00', '#0000FF']) {
      expect(oklchToHex(hexToOklch(color))).toBe(color)
    }
  })
})

describe('suggestColor', () => {
  const samples = colors(400)
  const rounds = samples.map((color, i) => [color, [samples[(i + 1) % 400]!, samples[(i + 2) % 400]!]] as const)

  it('is readable on every background, or no grey would be either', () => {
    let found = 0
    for (const [color, backgrounds] of rounds) {
      const suggestion = suggestColor(color, backgrounds)
      if (suggestion) {
        found += 1
        expect(lowestContrast(suggestion, backgrounds)).toBeGreaterThanOrEqual(MIN_CONTRAST)
      } else {
        const best = Math.max(...greys.map((grey) => lowestContrast(grey, backgrounds)))
        expect(best, `${color} on ${backgrounds.join()}`).toBeLessThan(MIN_CONTRAST + 0.1)
      }
    }
    expect(found).toBeGreaterThan(100)
  })

  it('always finds something for one background', () => {
    for (const [color, [background]] of rounds) expect(suggestColor(color, [background!])).not.toBeNull()
  })

  it('keeps the hue', () => {
    for (const [color, [background]] of rounds) {
      const [before, after] = [hexToOklch(color), hexToOklch(suggestColor(color, [background!])!)]
      // Rounding to 8 bits hides the hue of very dark, light, or grey colours.
      if (after.c < 0.04) continue
      const turn = Math.abs(Math.atan2(Math.sin(after.h - before.h), Math.cos(after.h - before.h)))
      expect(turn, color).toBeLessThan(0.06)
    }
  })

  it('stays as close as possible', () => {
    for (const [color, [background]] of rounds) {
      const { l, c, h } = hexToOklch(color)
      const distance = Math.abs(hexToOklch(suggestColor(color, [background!])!).l - l)
      for (const nearer of [distance - 0.02, distance / 2].filter((d) => d > 0)) {
        for (const lightness of [l - nearer, l + nearer].filter((value) => value > 0 && value < 1)) {
          expect(contrastRatio(oklchToHex({ l: lightness, c, h }), background!)).toBeLessThan(MIN_CONTRAST)
        }
      }
    }
  })

  it('leaves a readable colour alone', () => {
    expect(suggestColor('#17212C', ['#FFFFFF'])).toBe('#17212C')
  })
})

describe('the remembered theme', () => {
  const custom: Theme = { ...DEFAULT_LIGHT, id: 'user-0a1b2c3d', name: 'Zand' }
  const appearance = { follow_system: true, theme: 'montage', light_theme: custom.id, dark_theme: 'high-contrast' }
  beforeEach(() => localStorage.clear())

  it('is the same theme the settings give later on', () => {
    rememberTheme(appearance, [custom])
    expect(rememberedTheme(true)).toEqual(custom)
    expect(rememberedTheme(false).id).toBe('high-contrast')
    rememberTheme({ ...appearance, follow_system: false }, [custom])
    expect(rememberedTheme(true).id).toBe('montage')
  })

  it('falls back when nothing usable is stored', () => {
    expect(rememberedTheme(true)).toBe(DEFAULT_LIGHT)
    for (const stored of ['{', 'null', '[]', JSON.stringify({ dark: { ...custom, css: 'x' } })]) {
      localStorage.setItem('trendknip.theme', stored)
      expect(rememberedTheme(false)).toBe(DEFAULT_DARK)
    }
  })
})

it('falls back to a built-in theme when the chosen one is gone', () => {
  const gone = { follow_system: true, theme: 'x', light_theme: 'user-gone', dark_theme: 'user-gone' }
  expect(selectTheme(gone, true)).toBe(DEFAULT_LIGHT)
  expect(selectTheme({ ...gone, follow_system: false }, true)).toBe(DEFAULT_DARK)
})

it('applies a theme to the whole document', () => {
  const root = document.createElement('div')
  root.style.backgroundColor = '#FFFFFF'
  applyTheme({ ...DEFAULT_DARK, density: 'compact', type: { scale: 1.2 } }, root)
  expect(root.style.getPropertyValue('--tk-onaccent')).toBe('#1B2430')
  expect(root.style.getPropertyValue('--tk-scale')).toBe('1.2')
  expect(root.dataset.density).toBe('compact')
  expect(root.style.backgroundColor).toBe('')
})
