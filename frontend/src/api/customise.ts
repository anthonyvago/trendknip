import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { validateTheme, type Theme } from '../themes/themes'
import { choice, color, flag, identifier, name, nullable, number, record } from '../themes/validation'
import { request } from './client'

/** See docs/API.md. */
export interface CaptionStyle {
  id: string
  name: string
  builtin: boolean
  font: CaptionFont
  /** Font size as a fraction of the frame height. */
  size: number
  primary: string
  accent: string | null
  outline: string
  outline_width: number
  shadow: number
  bold: boolean
  all_caps: boolean
  /** Distance from the bottom, 0 to 1. */
  position: number
  words_per_line: number
  animation: 'none' | 'scale' | 'karaoke'
  scale_percent: number
  box: { color: string; opacity: number } | null
  /** CSS font size = size * frame height * css_font_scale. */
  css_font_scale: number
}
export type CaptionFont = 'Anton' | 'Inter' | 'Archivo'
export type StyleContent = Omit<CaptionStyle, 'builtin' | 'css_font_scale'>

export const STYLE_LIMITS = {
  size: { min: 0.02, max: 0.12 },
  outline_width: { min: 0, max: 12 },
  shadow: { min: 0, max: 10 },
  position: { min: 0, max: 0.9 },
  words_per_line: { min: 1, max: 10 },
  scale_percent: { min: 100, max: 160 },
} as const

const within = (field: keyof typeof STYLE_LIMITS, whole = false) =>
  number(STYLE_LIMITS[field].min, STYLE_LIMITS[field].max, whole)

export const checkStyle = record<StyleContent>({
  id: identifier,
  name,
  font: choice('Anton', 'Inter', 'Archivo'),
  size: within('size'),
  primary: color,
  accent: nullable(color),
  outline: color,
  outline_width: within('outline_width'),
  shadow: within('shadow'),
  bold: flag,
  all_caps: flag,
  position: within('position'),
  words_per_line: within('words_per_line', true),
  animation: choice('none', 'scale', 'karaoke'),
  scale_percent: within('scale_percent', true),
  box: nullable(record<{ color: string; opacity: number }>({ color, opacity: number(0, 1) })),
})

/** IDs of the user's own items. The backend accepts no others. */
export const newUserId = () =>
  `user-${[...crypto.getRandomValues(new Uint8Array(6))].map((byte) => byte.toString(16).padStart(2, '0')).join('')}`

const THEMES = ['themes']
const STYLES = ['caption-styles']
const SETTINGS = ['settings']

export const useThemes = () =>
  useQuery({
    queryKey: THEMES,
    queryFn: async () => {
      const themes = await request<unknown[]>('GET', '/api/themes')
      return themes.map(validateTheme).flatMap(({ value, problems }) => (problems.length ? [] : [value]))
    },
  })

export const useCaptionStyles = () =>
  useQuery({ queryKey: STYLES, queryFn: () => request<CaptionStyle[]>('GET', '/api/caption-styles') })

/** Save, remove, import, and export work the same for themes and styles. */
function useItemActions<T extends { id: string }>(path: string, listKey: string[]) {
  const queries = useQueryClient()
  // Removing an item can also change which one is in use.
  const refresh = () =>
    Promise.all([listKey, SETTINGS].map((queryKey) => queries.invalidateQueries({ queryKey })))
  return {
    save: useMutation({
      mutationFn: (item: T) => request<T>('PUT', `${path}/${item.id}`, item),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: (id: string) => request<void>('DELETE', `${path}/${id}`),
      onSuccess: refresh,
    }),
    importFile: useMutation({
      mutationFn: (file: string) => request<T>('POST', `${path}/import`, { path: file }),
      onSuccess: refresh,
    }),
    exportFile: useMutation({
      mutationFn: ({ id, file }: { id: string; file: string }) =>
        request<void>('POST', `${path}/${id}/export`, { path: file }),
    }),
  }
}

export const useThemeActions = () => useItemActions<Theme>('/api/themes', THEMES)
export const useStyleActions = () =>
  useItemActions<StyleContent>('/api/caption-styles', STYLES)

export const saveReport = (path: string) => request<void>('POST', '/api/reports', { path })
