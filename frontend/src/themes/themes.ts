/**
 * Theme tokens (SPECIFICATION.md, 10.3). The interface uses only these tokens,
 * never literal colours.
 */
export const COLOR_TOKENS = [
  'bg',
  'surface',
  'text',
  'muted',
  'accent',
  'onAccent',
  'good',
  'bad',
] as const
export type ColorToken = (typeof COLOR_TOKENS)[number]
export type Density = 'comfortable' | 'compact'

export interface Theme {
  id: string
  name: string
  mode: 'dark' | 'light'
  colors: Record<ColorToken, string>
  shape: { radius: number }
  type: { scale: number }
  density: Density
}

const base = {
  shape: { radius: 6 },
  type: { scale: 1 },
  density: 'comfortable',
} as const satisfies Partial<Theme>

export const BUILTIN_THEMES: readonly Theme[] = [
  {
    ...base,
    id: 'montage',
    name: 'Montage',
    mode: 'dark',
    colors: {
      bg: '#1B2430',
      surface: '#253142',
      text: '#F2F5F8',
      muted: '#A9B7C6',
      accent: '#FFC94A',
      onAccent: '#1B2430',
      good: '#6FD3A0',
      bad: '#FF8E84',
    },
  },
  {
    ...base,
    id: 'daylight',
    name: 'Daglicht',
    mode: 'light',
    colors: {
      bg: '#F3F6F9',
      surface: '#FFFFFF',
      text: '#17212C',
      muted: '#526171',
      accent: '#1F5FBF',
      onAccent: '#FFFFFF',
      good: '#1B7547',
      bad: '#B3322A',
    },
  },
  {
    ...base,
    id: 'high-contrast',
    name: 'Hoog contrast',
    mode: 'dark',
    colors: {
      bg: '#000000',
      surface: '#000000',
      text: '#FFFFFF',
      muted: '#E0E0E0',
      accent: '#FFE600',
      onAccent: '#000000',
      good: '#5CFFA1',
      bad: '#FF9C94',
    },
  },
]

export const DEFAULT_DARK = BUILTIN_THEMES[0]!
export const DEFAULT_LIGHT = BUILTIN_THEMES[1]!

/** Write a theme to CSS variables. Takes effect at once, no reload. */
export function applyTheme(theme: Theme, root: HTMLElement = document.documentElement) {
  for (const token of COLOR_TOKENS) {
    root.style.setProperty(`--tk-${token.toLowerCase()}`, theme.colors[token])
  }
  root.style.setProperty('--tk-radius', `${theme.shape.radius}px`)
  root.style.setProperty('--tk-scale', String(theme.type.scale))
  root.dataset.density = theme.density
  root.style.colorScheme = theme.mode
}

/** Pick the theme for the current settings. `custom` holds the user's own themes. */
export function selectTheme(
  appearance: { follow_system: boolean; theme: string; light_theme: string; dark_theme: string },
  systemIsLight: boolean,
  custom: readonly Theme[] = [],
): Theme {
  const id = !appearance.follow_system
    ? appearance.theme
    : systemIsLight
      ? appearance.light_theme
      : appearance.dark_theme
  const fallback = appearance.follow_system && systemIsLight ? DEFAULT_LIGHT : DEFAULT_DARK
  return [...custom, ...BUILTIN_THEMES].find((theme) => theme.id === id) ?? fallback
}
