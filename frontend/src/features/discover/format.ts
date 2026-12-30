import { formatDateTime } from '../../app/format'
import type { Language } from '../../i18n'

const DAY_S = 86_400
const STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ['year', 365 * DAY_S],
  ['month', 30 * DAY_S],
  ['week', 7 * DAY_S],
  ['day', DAY_S],
  ['hour', 3_600],
  ['minute', 60],
]

/** "2 days ago". */
export function formatAge(iso: string, language: Language, now = Date.now()): string {
  const seconds = (new Date(iso).getTime() - now) / 1000
  const [unit, size] = STEPS.find(([, step]) => Math.abs(seconds) >= step) ?? ['minute', 60]
  return new Intl.RelativeTimeFormat(language, { numeric: 'always' }).format(
    Math.trunc(seconds / size),
    unit,
  )
}

/** "14:05" today, "Wednesday 14:05" within a week, otherwise the full date. */
export function formatMoment(iso: string, language: Language, now = new Date()): string {
  const moment = new Date(iso)
  const time = { hour: '2-digit', minute: '2-digit' } as const
  if (moment.toDateString() === now.toDateString()) {
    return moment.toLocaleTimeString(language, time)
  }
  if (Math.abs(moment.getTime() - now.getTime()) < 6 * DAY_S * 1000) {
    return moment.toLocaleString(language, { weekday: 'long', ...time })
  }
  return formatDateTime(iso, language)
}
