import { expect, it } from 'vitest'

import type { Clip, ClipStatus } from '../../api/clips'
import { nextNew } from './deciding'

const clips = (...statuses: ClipStatus[]) =>
  statuses.map((status, i) => ({ id: String(i), status }) as Clip)

it('goes to the next clip that is new, and then from the top', () => {
  const list = clips('candidate', 'kept', 'discarded', 'candidate', 'exported')
  expect(nextNew(list, '0')).toBe('3')
  expect(nextNew(list, '3')).toBe('0')
  expect(nextNew(list, '4')).toBe('0')
})

it('finds nothing when every other clip is judged', () => {
  expect(nextNew(clips('kept', 'candidate', 'discarded'), '1')).toBeNull()
  expect(nextNew(clips('candidate'), '0')).toBeNull()
})
