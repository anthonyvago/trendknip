import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { checkStyle } from '../api/customise'
import { BUILTIN_THEMES, validateTheme } from './themes'
import { validate } from './validation'

interface Case {
  case: string
  path: string[]
  change: { set: unknown } | { delete: true } | null
  problems: [string, string][]
}
type Shared = Record<'theme' | 'style', object> &
  Record<'theme_cases' | 'style_cases', Case[]> & { builtin_theme_ids: string[] }

const shared = JSON.parse(
  readFileSync('../backend/tests/data/customise_cases.json', 'utf-8'),
) as Shared

function applyChange(base: object, { path, change }: Case): unknown {
  if (!change) return base
  if (path[0] === '*') return 'set' in change ? change.set : undefined
  const changed = structuredClone(base)
  const parent = path.slice(0, -1).reduce((at, key) => (at as Record<string, object>)[key]!, changed)
  const last = path.at(-1)!
  if ('set' in change) {
    // Assigning to `__proto__` would not create a field.
    Object.defineProperty(parent, last, { value: change.set, enumerable: true, configurable: true })
  } else {
    delete (parent as Record<string, unknown>)[last]
  }
  return changed
}

const pairs = (problems: { field: string; code: string }[]) =>
  problems.map(({ field, code }) => [field, code])

describe('rules shared with the backend', () => {
  it.each(shared.theme_cases)('theme: $case', (item) => {
    expect(pairs(validateTheme(applyChange(shared.theme, item)).problems)).toEqual(item.problems)
  })

  it.each(shared.style_cases)('style: $case', (item) => {
    const { problems } = validate(applyChange(shared.style, item), checkStyle)
    expect(pairs(problems)).toEqual(item.problems)
  })

  it('accepts the built-in themes', () => {
    expect(BUILTIN_THEMES.map(({ id }) => id)).toEqual(shared.builtin_theme_ids)
    for (const theme of BUILTIN_THEMES) expect(validateTheme(theme).problems).toEqual([])
  })
})
