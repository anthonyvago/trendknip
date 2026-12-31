import { describe, expect, it } from 'vitest'

import type { FeedSource } from '../../api/discover'
import { translate, type MessageKey, type Params } from '../../i18n'
import { formatAge, formatMoment } from './format'
import { sourceName } from './sources'

describe('formatAge', () => {
  const now = Date.parse('2026-12-30T12:00:00Z')

  it.each([
    ['2026-12-30T11:59:40Z', '0 minuten geleden'],
    ['2026-12-30T07:00:00Z', '5 uur geleden'],
    ['2026-12-28T11:00:00Z', '2 dagen geleden'],
    ['2026-12-10T12:00:00Z', '2 weken geleden'],
    ['2024-12-01T12:00:00Z', '2 jaar geleden'],
  ])('writes the age of %s', (iso, text) => {
    expect(formatAge(iso, 'nl', now)).toBe(text)
  })
})

describe('formatMoment', () => {
  const now = new Date(2026, 11, 30, 18, 0)
  const at = (day: number) => formatMoment(new Date(2026, 11, day, 14, 5).toISOString(), 'nl', now)

  it('shows only as much of the date as needed', () => {
    expect(at(30)).toBe('14:05')
    expect(at(29)).toBe('dinsdag 14:05')
    expect(at(10)).toContain('10 dec 2026')
  })
})

describe('sourceName', () => {
  const i18n = {
    language: 'nl' as const,
    t: (key: MessageKey, params?: Params) => translate('nl', key, params),
  }
  const source = (label: string, params: FeedSource['params']): FeedSource => ({
    id: '1',
    kind: 'popular',
    label,
    enabled: true, own: false,
    params,
    last_synced_at: null,
    last_error: null,
  })

  it('describes a popular list without a name', () => {
    const music = [{ value: '10', label: 'Muziek' }]
    expect(sourceName(source('', { region: 'DE', category_id: '10' }), i18n, music)).toBe(
      'Populair: Duitsland, Muziek',
    )
    expect(sourceName(source('Moestuin', { region: 'NL' }), i18n)).toBe('Moestuin')
  })
})
