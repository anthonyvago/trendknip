import type { ApprovedClip } from '../../api/publish'
import { addDays, dayKey, parseDay, toMoment, type DateProblem } from './dates'
import type { Draft } from './draft'

export type Spread = 'same' | 'day' | 'two_days' | 'weekdays'

/** Local date and time, as the date and time fields hold them. */
export interface Planned {
  day: string
  time: string
}

/** Several clips, each with its own moment. */
export const isSpread = (draft: Draft, clips: readonly unknown[]) =>
  draft.mode === 'schedule' && clips.length > 1 && draft.spread !== 'same'

/** The day of the clip at `index` in the series. Weekdays count from 0, Sunday. */
export function dayOf(start: Date, spread: Spread, weekdays: number[], index: number): Date {
  if (spread === 'same') return start
  if (spread !== 'weekdays') return addDays(start, spread === 'day' ? index : 2 * index)
  // Without a choice, once a week.
  const allowed = weekdays.length ? weekdays : [start.getDay()]
  let day = start
  for (let left = index; ; day = addDays(day, 1)) {
    if (allowed.includes(day.getDay()) && left-- === 0) return day
  }
}

/** When each clip goes online: what the user changed, or else what the pattern gives. */
export function plannedFor(draft: Draft, clips: Pick<ApprovedClip, 'id'>[]): Planned[] {
  const start = parseDay(draft.day)
  return clips.map(({ id }, index) => {
    const pattern = start && dayKey(dayOf(start, draft.spread, draft.weekdays, index))
    return draft.dates[id] ?? { day: pattern ?? '', time: draft.time }
  })
}

export const momentsOf = (
  draft: Draft,
  clips: Pick<ApprovedClip, 'id'>[],
  now: Date,
): (Date | DateProblem)[] =>
  plannedFor(draft, clips).map(({ day, time }) => toMoment(day, time, now))

/** "Part 2 of 5" for a clip in a series, or nothing. */
export const partOf = (draft: Draft, index: number, total: number): string =>
  draft.series && total > 1
    ? draft.seriesText.replace('{part}', String(index + 1)).replace('{total}', String(total)).trim()
    : ''

export function moved<T>(list: T[], from: number, to: number): T[] {
  const result = list.filter((_, index) => index !== from)
  result.splice(to, 0, list[from]!)
  return result
}
