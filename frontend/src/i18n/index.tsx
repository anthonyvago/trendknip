import { createContext, useCallback, useContext, useEffect, useMemo, type ReactNode } from 'react'

import en from './en'
import nl from './nl'

export type Language = 'nl' | 'en'

/** Dutch is the source of truth. `en` is typed against it, so a missing key fails the build. */
type Messages = typeof nl
export type MessageKey = keyof Messages & string
export type Params = Record<string, string | number>

const catalogs: Record<Language, Record<MessageKey, string>> = { nl, en }

export function detectLanguage(preferred: readonly string[] = navigator.languages): Language {
  return preferred[0]?.toLowerCase().startsWith('nl') ? 'nl' : 'en'
}

/** Fill `{name}` placeholders. With `count`, a `<key>.one` entry is used for exactly one. */
export function translate(language: Language, key: MessageKey, params: Params = {}): string {
  const catalog: Record<string, string> = catalogs[language]
  const template = (params.count === 1 ? catalog[`${key}.one`] : undefined) ?? catalog[key] ?? key
  return template.replace(/\{(\w+)\}/g, (whole, name: string) =>
    name in params ? String(params[name]) : whole,
  )
}

interface I18n {
  language: Language
  t: (key: MessageKey, params?: Params) => string
}

const Context = createContext<I18n>({
  language: 'nl',
  t: (key, params) => translate('nl', key, params),
})

export function I18nProvider({ language, children }: { language: Language; children: ReactNode }) {
  const t = useCallback(
    (key: MessageKey, params?: Params) => translate(language, key, params),
    [language],
  )
  useEffect(() => {
    document.documentElement.lang = language
  }, [language])
  const value = useMemo(() => ({ language, t }), [language, t])
  return <Context.Provider value={value}>{children}</Context.Provider>
}

export const useI18n = () => useContext(Context)

/** True when a key exists. Used for server error codes, which may be newer than this build. */
export function hasMessage(key: string): key is MessageKey {
  return key in nl
}
