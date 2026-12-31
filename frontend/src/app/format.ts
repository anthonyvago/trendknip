import type { Language } from '../i18n'

/** 65 -> "1:05", 3850 -> "1:04:10". */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds))
  const [h, m, s] = [Math.floor(total / 3600), Math.floor((total % 3600) / 60), total % 60]
  const tail = `${h ? String(m).padStart(2, '0') : m}:${String(s).padStart(2, '0')}`
  return h ? `${h}:${tail}` : tail
}

export function formatBytes(bytes: number, language: Language): string {
  const units = ['B', 'kB', 'MB', 'GB', 'TB']
  const power = bytes < 1 ? 0 : Math.min(units.length - 1, Math.floor(Math.log10(bytes) / 3))
  const value = bytes / 1000 ** power
  const digits = power > 0 && value < 10 ? 1 : 0
  return `${value.toLocaleString(language, { maximumFractionDigits: digits })} ${units[power]}`
}

export const formatNumber = (value: number, language: Language) =>
  value.toLocaleString(language, { notation: value >= 10_000 ? 'compact' : 'standard' })

export const formatTime = (iso: string, language: Language) =>
  new Date(iso).toLocaleTimeString(language, { timeStyle: 'short' })

export const formatDateTime = (iso: string, language: Language) =>
  new Date(iso).toLocaleString(language, { dateStyle: 'medium', timeStyle: 'short' })
