import { expect, it } from 'vitest'

import type { Clip, ClipStatus } from '../../api/clips'
import { filtered, neighbourOf } from './clipFilter'

const all = (['candidate', 'kept', 'discarded', 'candidate', 'exported'] as ClipStatus[]).map(
  (status, i) => ({ id: String(i), status }) as Clip,
)
const ids = (clips: Clip[]) => clips.map(({ id }) => id).join('')

it('shows the clips with one status', () => {
  expect(ids(filtered(all, 'all'))).toBe('01234')
  expect(ids(filtered(all, 'candidate'))).toBe('03')
  expect(ids(filtered(all, 'kept'))).toBe('1')
  expect(ids(filtered(all, 'exported'))).toBe('4')
})

it('steps through what is shown, also from a clip that is hidden', () => {
  const shown = filtered(all, 'candidate')
  expect(neighbourOf(all, shown, '0', 1)).toBe('3')
  expect(neighbourOf(all, shown, '1', 1)).toBe('3')
  expect(neighbourOf(all, shown, '1', -1)).toBe('0')
  expect(neighbourOf(all, shown, '3', 1)).toBeUndefined()
})
