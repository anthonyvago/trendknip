import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from 'react'

import type { CaptionStyle } from '../../api/clips'
import { useThemes } from '../../api/customise'
import { useSettings } from '../../api/settings'
import { rememberTheme } from '../../themes/cache'
import { applyTheme, BUILTIN_THEMES, isBuiltin, selectTheme, type Theme } from '../../themes/themes'

/** An item being edited. It lives here, so a look at another screen does not lose it. */
export interface Draft<T> {
  item: T
  original: T
  isNew: boolean
}

interface Customise {
  /** Built-in themes first, then the user's own. */
  themes: readonly Theme[]
  themeDraft: Draft<Theme> | null
  setThemeDraft: (draft: Draft<Theme> | null) => void
  styleDraft: Draft<CaptionStyle> | null
  setStyleDraft: (draft: Draft<CaptionStyle> | null) => void
  /** Set by the theme editor. Other screens then remind the user of the unsaved theme. */
  editorVisible: boolean
  setEditorVisible: (visible: boolean) => void
}

const Context = createContext<Customise | null>(null)

const lightScheme = matchMedia('(prefers-color-scheme: light)')
const onSchemeChange = (notify: () => void) => {
  lightScheme.addEventListener('change', notify)
  return () => lightScheme.removeEventListener('change', notify)
}
export const useSystemIsLight = () => useSyncExternalStore(onSchemeChange, () => lightScheme.matches)

/** Applies the chosen theme, or the one being edited, to the whole app. */
export function CustomiseProvider({ children }: { children: ReactNode }) {
  const appearance = useSettings().data?.appearance
  const { data: own, isError } = useThemes()
  const systemIsLight = useSystemIsLight()
  const [themeDraft, setThemeDraft] = useState<Draft<Theme> | null>(null)
  const [styleDraft, setStyleDraft] = useState<Draft<CaptionStyle> | null>(null)
  const [editorVisible, setEditorVisible] = useState(false)

  useEffect(() => {
    if (themeDraft) {
      applyTheme(themeDraft.item)
      return
    }
    if (!appearance) return
    const chosen = [appearance.theme, appearance.light_theme, appearance.dark_theme]
    // Until the user's own themes are here, the remembered theme stays in place.
    if (!own && !isError && !chosen.every(isBuiltin)) return
    applyTheme(selectTheme(appearance, systemIsLight, own))
    if (own) rememberTheme(appearance, own)
  }, [appearance, own, isError, systemIsLight, themeDraft])

  const value = useMemo(
    () => ({
      themes: [...BUILTIN_THEMES, ...(own ?? [])],
      themeDraft,
      setThemeDraft,
      styleDraft,
      setStyleDraft,
      editorVisible,
      setEditorVisible,
    }),
    [own, themeDraft, styleDraft, editorVisible],
  )
  return <Context.Provider value={value}>{children}</Context.Provider>
}

export function useCustomise(): Customise {
  const value = useContext(Context)
  if (!value) throw new Error('CustomiseProvider is missing')
  return value
}
