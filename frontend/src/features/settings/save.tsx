import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

import { useSettings, useUpdateSettings, type Settings, type SettingsPatch } from '../../api/settings'
import { useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { isTopicLimit } from '../discover/IntervalField'

interface Save {
  /** What the user chose, including changes that are still being saved. */
  settings: Settings
  save: (patch: SettingsPatch, onSaved?: () => void) => void
  /** Why the last change was refused. */
  error: unknown
}

const isObject = (value: unknown): value is object =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

/** Merge nested objects and replace everything else, like the backend does. */
export function merge<T extends object>(current: T, patch: object): T {
  const merged = { ...current } as Record<string, unknown>
  for (const [key, value] of Object.entries(patch)) {
    const old = merged[key]
    merged[key] = isObject(old) && isObject(value) ? merge(old, value) : value
  }
  return merged as T
}

const Context = createContext<Save | null>(null)

/** Gives the screens inside it the settings, and shows quietly whether a change was saved. */
export function SaveProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const stored = useSettings().data
  const [pending, setPending] = useState<SettingsPatch>({})
  const { mutate, reset, isSuccess, submittedAt, error } = useUpdateSettings()

  useEffect(() => {
    if (!isSuccess) return
    const timer = setTimeout(reset, 2000)
    return () => clearTimeout(timer)
  }, [isSuccess, submittedAt, reset])

  if (!stored) return null
  const save: Save['save'] = (patch, onSaved) => {
    setPending((current) => merge(current, patch))
    // Only called for the last of several changes, so nothing jumps back in between.
    mutate(patch, { onSuccess: onSaved, onSettled: () => setPending({}) })
  }
  return (
    <Context.Provider value={{ settings: merge(stored, pending), save, error }}>
      {children}
      <div className="pointer-events-none fixed top-[calc(1.5rem+var(--update-bar))] right-6 z-40 max-w-sm text-sm">
        <p role="status">
          {isSuccess && (
            <span className="rounded-tk border border-line bg-surface px-3 py-2 text-good shadow-lg">
              {t('settings.saved')}
            </span>
          )}
        </p>
        {/* The interval explains its own limit, next to the field. */}
        {error && !isTopicLimit(error) && (
          <p role="alert" className="rounded-tk border border-bad bg-surface px-3 py-2 shadow-lg">
            {t('settings.not_saved')} {errorText(error)}
          </p>
        )}
      </div>
    </Context.Provider>
  )
}

export function useSave(): Save {
  const value = useContext(Context)
  if (!value) throw new Error('useSave needs a SaveProvider')
  return value
}
