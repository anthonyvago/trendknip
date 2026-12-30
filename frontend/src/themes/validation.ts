/**
 * Strict checks for theme and style files. The backend has the final say
 * (backend/trendknip/customise/validation.py); both follow the same shared cases
 * in backend/tests/data/customise_cases.json.
 *
 * Here they guard what the interface is about to apply: the theme remembered for
 * the start screen, and themes that arrive from the backend.
 */
export interface Problem {
  field: string
  code: string
}

/** Returns the cleaned value and adds what is wrong. The value only counts without problems. */
export type Check<T> = (value: unknown, field: string, problems: Problem[]) => T

export const MAX_NAME = 60

const COLOR = /^#[0-9A-Fa-f]{6}$/
const ID = /^[a-z0-9][a-z0-9_-]{0,63}$/
/** Control characters, marks that change the reading direction, and halves of characters. */
// eslint-disable-next-line no-control-regex
const UNSAFE = /[\u0000-\u001f\u007f-\u009f\u2028-\u202e\u2066-\u2069\ud800-\udfff\ufeff]/u

export const isColor = (value: unknown): value is string =>
  typeof value === 'string' && COLOR.test(value)

/** A check for one value: `valid` decides, `code` says what is wrong. */
const single =
  <T>(code: string, valid: (value: unknown) => boolean, clean = (value: T): T => value): Check<T> =>
  (value, field, problems) => {
    if (valid(value)) return clean(value as T)
    problems.push({ field, code })
    return value as T
  }

export const number = (low: number, high: number, whole = false): Check<number> =>
  single('bad_number', (value) => {
    if (typeof value !== 'number') return false
    return value >= low && value <= high && (!whole || Number.isInteger(value))
  })

export const choice = <T extends string>(...options: T[]): Check<T> =>
  single('bad_choice', (value) => options.includes(value as T))

export const color: Check<string> = single('bad_color', isColor, (value) => value.toUpperCase())

export const flag: Check<boolean> = single('bad_flag', (value) => typeof value === 'boolean')

export const identifier: Check<string> = single(
  'bad_id',
  (value) => typeof value === 'string' && ID.test(value),
)

export const name: Check<string> = single(
  'bad_name',
  (value) => {
    if (typeof value !== 'string' || UNSAFE.test(value)) return false
    const length = [...value.trim()].length
    return length >= 1 && length <= MAX_NAME
  },
  (value) => value.trim(),
)

export const nullable =
  <T>(check: Check<T>): Check<T | null> =>
  (value, field, problems) =>
    value === null ? null : check(value, field, problems)

/** An object with exactly these fields. */
export const record =
  <T extends object>(fields: { [K in keyof T]: Check<T[K]> }): Check<T> =>
  (value, field, problems) => {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
      problems.push({ field, code: 'not_an_object' })
      return value as T
    }
    const prefix = field ? `${field}.` : ''
    const entries = new Map(Object.entries(value))
    for (const key of entries.keys()) {
      if (!Object.hasOwn(fields, key)) problems.push({ field: prefix + key, code: 'unknown' })
    }
    const cleaned: Partial<T> = {}
    for (const key of Object.keys(fields) as (keyof T & string)[]) {
      if (entries.has(key)) cleaned[key] = fields[key](entries.get(key), prefix + key, problems)
      else problems.push({ field: prefix + key, code: 'missing' })
    }
    return cleaned as T
  }

export function validate<T>(value: unknown, check: Check<T>): { value: T; problems: Problem[] } {
  const problems: Problem[] = []
  return { value: check(value, '', problems), problems }
}
