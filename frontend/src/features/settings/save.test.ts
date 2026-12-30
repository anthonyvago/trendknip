import { expect, it } from 'vitest'

import { merge } from './save'

it('merges like the backend: objects per field, lists and null as a whole', () => {
  const current = { general: { language: 'nl', seen: ['a'] }, clips: { max: 10 } }
  expect(merge(current, { general: { language: null, seen: ['b'] } })).toEqual({
    general: { language: null, seen: ['b'] },
    clips: { max: 10 },
  })
  expect(current.general.language).toBe('nl')
})
