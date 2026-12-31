import type { Settings } from '../../api/settings'
import { DEFAULT_DARK, DEFAULT_LIGHT, type Theme } from '../../themes/themes'

type Appearance = Settings['appearance']

/** The chosen theme among the light or the dark ones. */
export const chosenId = (appearance: Appearance, mode: Theme['mode']) =>
  !appearance.follow_system
    ? appearance.theme
    : mode === 'light'
      ? appearance.light_theme
      : appearance.dark_theme

/**
 * The change in settings that puts a theme to use. When the app follows the system, a
 * light theme serves the light moments and a dark one the dark moments.
 */
export function choose(appearance: Appearance, theme: Theme): Partial<Appearance> {
  if (!appearance.follow_system) return { theme: theme.id }
  if (theme.mode === 'light') {
    return {
      light_theme: theme.id,
      // It was dark until the user changed it.
      ...(appearance.dark_theme === theme.id && { dark_theme: DEFAULT_DARK.id }),
    }
  }
  return {
    dark_theme: theme.id,
    ...(appearance.light_theme === theme.id && { light_theme: DEFAULT_LIGHT.id }),
  }
}

export const DEFAULT_APPEARANCE: Appearance = {
  follow_system: true,
  theme: DEFAULT_DARK.id,
  light_theme: DEFAULT_LIGHT.id,
  dark_theme: DEFAULT_DARK.id,
}

export const isDefault = (appearance: Appearance) =>
  (Object.keys(DEFAULT_APPEARANCE) as (keyof Appearance)[]).every(
    (key) => appearance[key] === DEFAULT_APPEARANCE[key],
  )
