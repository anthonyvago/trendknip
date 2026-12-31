import type { Language } from '../../i18n'

/*
 * Days are local dates in the time zone of the computer. Stepping goes through
 * the calendar fields, never through 24 hours, because a day with a clock change
 * lasts 23 or 25 hours.
 */
const pad = (value: number) => String(value).padStart(2, '0')

/** Local date as `2027-01-15`, the format of `<input type="date">`. */
export const dayKey = (date: Date) =>
  `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`

/** Local time as `18:05`, the format of `<input type="time">`. */
export const timeKey = (date: Date) => `${pad(date.getHours())}:${pad(date.getMinutes())}`

export function parseDay(key: string): Date | null {
  const [, year, month, day] = /^(\d{4})-(\d{2})-(\d{2})$/.exec(key) ?? []
  if (!year) return null
  const date = new Date(Number(year), Number(month) - 1, Number(day))
  return dayKey(date) === key ? date : null
}

export const addDays = (day: Date, count: number) =>
  new Date(day.getFullYear(), day.getMonth(), day.getDate() + count)

/** Same day in another month, or its last day when that month is shorter. */
export function addMonths(day: Date, count: number): Date {
  const lastDay = new Date(day.getFullYear(), day.getMonth() + count + 1, 0)
  return new Date(
    lastDay.getFullYear(),
    lastDay.getMonth(),
    Math.min(day.getDate(), lastDay.getDate()),
  )
}

/** The week around a day, Monday first. */
export function weekDays(day: Date): Date[] {
  const monday = addDays(day, -((day.getDay() + 6) % 7))
  return Array.from({ length: 7 }, (_, index) => addDays(monday, index))
}

/** Whole weeks that cover the month of a day. */
export function monthDays(day: Date): Date[] {
  const first = weekDays(new Date(day.getFullYear(), day.getMonth(), 1))[0]!
  const last = weekDays(new Date(day.getFullYear(), day.getMonth() + 1, 0))[6]!
  const days = [first]
  while (dayKey(days.at(-1)!) !== dayKey(last)) days.push(addDays(days.at(-1)!, 1))
  return days
}

export type DateProblem = 'date_required' | 'date_skipped' | 'date_in_past'

/** The moment for a local date and time, or why there is none. */
export function toMoment(day: string, time: string, now: Date): Date | DateProblem {
  if (!parseDay(day) || !/^\d{2}:\d{2}$/.test(time)) return 'date_required'
  const moment = new Date(`${day}T${time}`)
  // In spring an hour does not exist. JavaScript silently moves it, we ask.
  if (timeKey(moment) !== time) return 'date_skipped'
  return moment <= now ? 'date_in_past' : moment
}

/** Date, time, and time zone in full, so there is no doubt when something goes online. */
export const formatMoment = (moment: Date, language: Language) =>
  moment.toLocaleString(language, {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZoneName: 'short',
  })

/** "za 2 jan 18:05", for a list. */
export const formatShort = (moment: Date, language: Language) =>
  moment.toLocaleString(language, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })

export const formatTime = (moment: Date, language: Language) =>
  moment.toLocaleTimeString(language, { hour: '2-digit', minute: '2-digit' })

export const formatDay = (day: Date, language: Language) =>
  day.toLocaleDateString(language, { weekday: 'long', day: 'numeric', month: 'long' })

/** "januari 2027" for a month, "4 – 10 januari 2027" for a week. */
export function formatPeriod(view: 'month' | 'week', day: Date, language: Language): string {
  if (view === 'month') return day.toLocaleDateString(language, { month: 'long', year: 'numeric' })
  const days = weekDays(day)
  return new Intl.DateTimeFormat(language, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).formatRange(days[0]!, days[6]!)
}

export const timeZoneName = () => Intl.DateTimeFormat().resolvedOptions().timeZone
