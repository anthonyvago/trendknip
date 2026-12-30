import { DEFAULT_DARK, DEFAULT_LIGHT, selectTheme, validateTheme, type Appearance, type Theme } from './themes'

/**
 * Remembers the chosen theme for the moments before the backend answers, so the
 * window never opens in the wrong colours. public/first-paint.js reads it too.
 */
const KEY = 'trendknip.theme'

/** Keeps one theme for each system preference, because that can change while the app is closed. */
export function rememberTheme(appearance: Appearance, custom: readonly Theme[]) {
  const themes = {
    light: selectTheme(appearance, true, custom),
    dark: selectTheme(appearance, false, custom),
  }
  try {
    localStorage.setItem(KEY, JSON.stringify(themes))
  } catch {
    // Without storage the app starts in a built-in theme.
  }
}

export function rememberedTheme(systemIsLight: boolean): Theme {
  try {
    const themes = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Record<string, unknown>
    const { value, problems } = validateTheme(themes[systemIsLight ? 'light' : 'dark'])
    if (problems.length === 0) return value
  } catch {
    // Unreadable: the same as nothing remembered.
  }
  return systemIsLight ? DEFAULT_LIGHT : DEFAULT_DARK
}
