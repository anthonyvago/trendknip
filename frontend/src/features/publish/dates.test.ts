import { afterAll, beforeAll, describe, expect, it } from 'vitest'

import {
  addDays,
  addMonths,
  dayKey,
  formatMoment,
  monthDays,
  parseDay,
  toMoment,
  weekDays,
} from './dates'

const originalZone = process.env.TZ
const longAgo = new Date('2020-01-01T00:00:00Z')
const day = (key: string) => parseDay(key)!

describe('in Amsterdam', () => {
  beforeAll(() => {
    process.env.TZ = 'Europe/Amsterdam'
  })
  afterAll(() => {
    process.env.TZ = originalZone
  })

  it('turns local time into a moment, in winter and in summer', () => {
    expect(toMoment('2027-01-15', '18:00', longAgo)).toEqual(new Date('2027-01-15T17:00:00Z'))
    expect(toMoment('2027-07-15', '18:00', longAgo)).toEqual(new Date('2027-07-15T16:00:00Z'))
  })

  it('refuses a time that the clock skips in spring', () => {
    expect(toMoment('2027-03-28', '02:30', longAgo)).toBe('date_skipped')
    expect(toMoment('2027-03-28', '03:00', longAgo)).toEqual(new Date('2027-03-28T01:00:00Z'))
  })

  it('takes the first of the two when the clock goes back, and shows which one', () => {
    const moment = toMoment('2027-10-31', '02:30', longAgo) as Date
    expect(moment).toEqual(new Date('2027-10-31T00:30:00Z'))
    expect(formatMoment(moment, 'nl')).toMatch(/zondag 31 oktober 2027.*02:30.*(CEST|GMT\+2)/)
  })

  it('refuses missing, impossible, and past dates', () => {
    expect(toMoment('', '18:00', longAgo)).toBe('date_required')
    expect(toMoment('2027-01-15', '', longAgo)).toBe('date_required')
    expect(toMoment('2027-02-30', '18:00', longAgo)).toBe('date_required')
    const now = new Date('2027-01-15T17:00:00Z')
    expect(toMoment('2027-01-15', '18:00', now)).toBe('date_in_past')
    expect(toMoment('2027-01-15', '18:01', now)).toBeInstanceOf(Date)
  })

  it('steps over days with a clock change without losing or repeating one', () => {
    expect(dayKey(addDays(day('2027-03-27'), 1))).toBe('2027-03-28')
    expect(dayKey(addDays(day('2027-03-28'), 1))).toBe('2027-03-29')
    for (const month of ['2027-03-15', '2027-10-15']) {
      const keys = monthDays(day(month)).map(dayKey)
      expect(new Set(keys).size).toBe(keys.length)
      expect(keys.length % 7).toBe(0)
    }
  })

  it('puts a moment late in the evening UTC on the local day', () => {
    expect(dayKey(new Date('2027-01-15T23:30:00Z'))).toBe('2027-01-16')
  })
})

it('starts weeks on Monday', () => {
  expect(weekDays(day('2027-01-03')).map(dayKey)).toEqual([
    '2026-12-28',
    '2026-12-29',
    '2026-12-30',
    '2026-12-31',
    '2027-01-01',
    '2027-01-02',
    '2027-01-03',
  ])
})

it('covers a month with whole weeks', () => {
  const january = monthDays(day('2027-01-15')).map(dayKey)
  expect([january[0], january.at(-1), january.length]).toEqual(['2026-12-28', '2027-01-31', 35])
  expect(monthDays(day('2027-02-15'))).toHaveLength(28)
})

it('keeps the day within a shorter month', () => {
  expect(dayKey(addMonths(day('2027-01-31'), 1))).toBe('2027-02-28')
  expect(dayKey(addMonths(day('2027-01-31'), -2))).toBe('2026-11-30')
  expect(dayKey(addMonths(day('2027-12-15'), 1))).toBe('2028-01-15')
})
