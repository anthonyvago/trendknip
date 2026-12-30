import { describe, expect, it } from 'vitest'

import manual from '../../../docs/MANUAL.md?raw'
import testPlan from '../../../docs/TESTPLAN.md?raw'
import en from './en'

/** The interface uses curly apostrophes, the documents straight ones. */
const straight = (text: string) => text.replaceAll('’', "'")

describe.each([
  { name: 'MANUAL.md', document: manual },
  { name: 'TESTPLAN.md', document: testPlan },
])('$name', ({ document }) => {
  it('only has bold text that is exactly in the interface', () => {
    const texts = new Set(Object.values(en).map(straight))
    const quoted = [...document.matchAll(/\*\*(.+?)\*\*/g)].map((match) => match[1]!)
    expect(quoted.length).toBeGreaterThan(20)
    expect(quoted.filter((text) => !texts.has(text))).toEqual([])
  })
})
