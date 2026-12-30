import { hexToOklch, linearRgb, oklchToHex } from './oklch'
import type { ColorToken, Theme } from './themes'

export const MIN_CONTRAST = 4.5

export function luminance(hex: string): number {
  const [r, g, b] = linearRgb(hex)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** WCAG contrast ratio between two `#RRGGBB` colours, from 1 to 21. */
export function contrastRatio(a: string, b: string): number {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number]
  return (high + 0.05) / (low + 0.05)
}

/** The lowest contrast of a colour on any of these backgrounds. */
export const lowestContrast = (color: string, backgrounds: readonly string[]) =>
  Math.min(...backgrounds.map((background) => contrastRatio(color, background)))

const STEP = 0.0025

/**
 * The colour with the same hue and the nearest lightness that is readable on every
 * background. Null when no colour is, because the backgrounds lie too far apart.
 */
export function suggestColor(color: string, backgrounds: readonly string[]): string | null {
  const { l, c, h } = hexToOklch(color)
  for (let distance = 0; distance <= 1 + STEP; distance += STEP) {
    const candidates = [l + distance, l - distance]
      .filter((lightness) => lightness > -STEP && lightness < 1 + STEP)
      .map((lightness) => oklchToHex({ l: Math.min(1, Math.max(0, lightness)), c, h }))
      .filter((candidate) => lowestContrast(candidate, backgrounds) >= MIN_CONTRAST)
    if (candidates[0]) return candidates[0]
  }
  return null
}

/** Which colours carry text, and on what. Everything else is decoration. */
const BACKGROUNDS: Partial<Record<ColorToken, readonly ColorToken[]>> = {
  text: ['bg', 'surface'],
  muted: ['bg', 'surface'],
  accent: ['bg', 'surface'],
  good: ['bg', 'surface'],
  bad: ['bg', 'surface'],
  onAccent: ['accent'],
}

/**
 * With less contrast than this, a user could not find the way back to another theme.
 * Such a theme can be edited, but not used.
 */
const MIN_USABLE = 2.5

export const isUsable = ({ text, bg, surface }: Theme['colors']) =>
  lowestContrast(text, [bg, surface]) >= MIN_USABLE

export interface ContrastWarning {
  token: ColorToken
  /** The background on which this colour is hardest to read. */
  on: ColorToken
  ratio: number
  suggestion: string | null
}

export function contrastWarnings(colors: Theme['colors']): ContrastWarning[] {
  return (Object.entries(BACKGROUNDS) as [ColorToken, ColorToken[]][]).flatMap(([token, on]) => {
    const worst = on
      .map((background) => ({
        on: background,
        ratio: contrastRatio(colors[token], colors[background]),
      }))
      .sort((a, b) => a.ratio - b.ratio)[0]!
    if (worst.ratio >= MIN_CONTRAST) return []
    const suggestion = suggestColor(
      colors[token],
      on.map((background) => colors[background]),
    )
    return [{ token, ...worst, suggestion }]
  })
}
