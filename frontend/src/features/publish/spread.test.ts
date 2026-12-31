import { expect, it } from 'vitest'

import { dayKey, parseDay } from './dates'
import { EMPTY_DRAFT } from './draft'
import { readFigure } from './figures'
import { dayOf, momentsOf, moved, partOf, plannedFor, type Spread } from './spread'

const days = (spread: Spread, weekdays: number[] = [], start = '2027-03-26') =>
  [0, 1, 2, 3].map((index) => dayKey(dayOf(parseDay(start)!, spread, weekdays, index)))

it('spreads over days, also over the change of the clock', () => {
  expect(days('day')).toEqual(['2027-03-26', '2027-03-27', '2027-03-28', '2027-03-29'])
  expect(days('two_days')).toEqual(['2027-03-26', '2027-03-28', '2027-03-30', '2027-04-01'])
})

it('takes the chosen weekdays from the first day on', () => {
  // Friday 26 March; Monday and Thursday.
  expect(days('weekdays', [1, 4])).toEqual(['2027-03-29', '2027-04-01', '2027-04-05', '2027-04-08'])
  expect(days('weekdays', [5])).toEqual(['2027-03-26', '2027-04-02', '2027-04-09', '2027-04-16'])
  expect(days('weekdays')).toEqual(['2027-03-26', '2027-04-02', '2027-04-09', '2027-04-16'])
})

const clips = [{ id: 'a' }, { id: 'b' }]
const draft = { ...EMPTY_DRAFT, day: '2027-01-15', time: '18:00', spread: 'day' as const }

it('keeps a moment that was changed by hand', () => {
  const dates = { b: { day: '2027-02-01', time: '09:00' } }
  expect(plannedFor({ ...draft, dates }, clips)).toEqual([
    { day: '2027-01-15', time: '18:00' },
    { day: '2027-02-01', time: '09:00' },
  ])
})

it('says which clip has no usable moment', () => {
  const dates = { a: { day: '2020-01-01', time: '09:00' } }
  const [first, second] = momentsOf({ ...draft, dates }, clips, new Date('2027-01-01T00:00:00Z'))
  expect(first).toBe('date_in_past')
  expect(second).toBeInstanceOf(Date)
})

it('numbers a series, and only a series', () => {
  const series = { ...draft, series: true, seriesText: 'Part {part} of {total}' }
  expect(partOf(series, 1, 3)).toBe('Part 2 of 3')
  expect(partOf(series, 0, 1)).toBe('')
  expect(partOf(draft, 1, 3)).toBe('')
})

it('changes the order', () => {
  expect(moved(['a', 'b', 'c'], 0, 1)).toEqual(['b', 'a', 'c'])
  expect(moved(['a', 'b', 'c'], 2, 0)).toEqual(['c', 'a', 'b'])
})

it('reads figures the way YouTube Studio writes them', () => {
  const views = (text: string) => readFigure('views', text)
  expect(['1,234', '1.234', '1234', ' 12 345 '].map(views)).toEqual([1234, 1234, 1234, 12345])
  expect(['1.2K', '1,2K', '3 mln.', '1.234.567'].map(views)).toEqual([1200, 1200, 3e6, 1234567])
  expect(views('')).toBeNull()
  expect(['veel', '-3', '1.25', '1,2,3'].map(views)).toEqual([undefined, undefined, undefined, undefined])
  expect(['71,5%', '71.5', '100'].map((t) => readFigure('viewed_percent', t))).toEqual([71.5, 71.5, 100])
  expect(readFigure('viewed_percent', '101')).toBeUndefined()
  expect(readFigure('average_percent', '134%')).toBe(134)
})
