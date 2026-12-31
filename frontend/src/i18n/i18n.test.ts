import { describe, expect, it } from 'vitest'

import en from './en'
import nl from './nl'
import { detectLanguage, translate } from './index'

const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()

describe('translations', () => {
  it('has the same keys and placeholders in both languages', () => {
    expect(Object.keys(en).sort()).toEqual(Object.keys(nl).sort())
    for (const key of Object.keys(nl) as (keyof typeof nl)[]) {
      expect(placeholders(en[key]), key).toEqual(placeholders(nl[key]))
      expect(en[key].trim(), key).not.toBe('')
      expect(nl[key].trim(), key).not.toBe('')
    }
  })

  it('has one name for the YouTube key', () => {
    const others = /sleutel van (Google|YouTube)|key from (Google|YouTube)|Google(-sleutel| key)/i
    for (const text of [...Object.values(nl), ...Object.values(en)]) expect(text).not.toMatch(others)
  })

  it('never promises that a clip will do well', () => {
    const promises = /\bvira(al|l)\b|gegarandeerd|guaranteed/i
    for (const text of [...Object.values(nl), ...Object.values(en)]) expect(text).not.toMatch(promises)
  })

  it('follows the system language and falls back to English', () => {
    expect(detectLanguage(['nl-BE'])).toBe('nl')
    expect(detectLanguage(['de-DE'])).toBe('en')
    expect(detectLanguage([])).toBe('en')
  })

  it('translates', () => {
    expect(translate('en', 'app.name')).toBe('TrendKnip')
  })
})
