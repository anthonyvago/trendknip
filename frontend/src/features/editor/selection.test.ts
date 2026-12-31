import { expect, it } from 'vitest'

import { add, all, extend, noSelection, toggle } from './selection'

const order = ['a', 'b', 'c', 'd']
const ids = ({ ids }: { ids: ReadonlySet<string> }) => [...ids].sort().join('')

it('adds and removes one clip', () => {
  const one = toggle(noSelection, 'b')
  expect(ids(one)).toBe('b')
  expect(ids(toggle(one, 'b'))).toBe('')
})

it('takes the open clip along with the first Ctrl and click', () => {
  const two = add(noSelection, 'a', 'c')
  expect(ids(two)).toBe('ac')
  expect(ids(add(two, 'a', 'd'))).toBe('acd')
  expect(ids(add(noSelection, 'a', 'a'))).toBe('a')
})

it('grows and shrinks a range from where it started, in both directions', () => {
  const down = extend(noSelection, order, 'b', 'c')
  expect(ids(down)).toBe('bc')
  expect(ids(extend(down, order, 'c', 'd'))).toBe('bcd')
  expect(ids(extend(down, order, 'c', 'b'))).toBe('b')
  expect(ids(extend(down, order, 'b', 'a'))).toBe('ab')
})

it('selects everything', () => expect(ids(all(order))).toBe('abcd'))
