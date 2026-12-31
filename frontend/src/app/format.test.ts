import { expect, it } from 'vitest'

import { formatBytes, formatDuration } from './format'

it('formats durations', () => {
  expect(formatDuration(5)).toBe('0:05')
  expect(formatDuration(1122)).toBe('18:42')
  expect(formatDuration(3850)).toBe('1:04:10')
})

it('formats sizes', () => {
  expect(formatBytes(0, 'en')).toBe('0 B')
  expect(formatBytes(1_500_000, 'nl')).toBe('1,5 MB')
  expect(formatBytes(48_000_000_000, 'en')).toBe('48 GB')
})
