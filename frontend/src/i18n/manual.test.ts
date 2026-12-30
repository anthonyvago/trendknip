import { describe, expect, it } from 'vitest'

import english from '../../../docs/HANDLEIDING.en.md?raw'
import dutch from '../../../docs/HANDLEIDING.md?raw'
import testPlan from '../../../docs/TESTPLAN.md?raw'
import en from './en'
import publishEn from './en/publish'
import nl from './nl'

/** The interface uses curly apostrophes, the documents straight ones. */
const straight = (text: string) => text.replaceAll('’', "'")

/** Chapters about a part of the app that is not in this branch yet. */
const NOT_BUILT = Object.keys(publishEn).length
  ? []
  : ['Een clip plaatsen via Postiz', 'Posting a clip through Postiz', 'Fase 5: publiceren']

describe.each([
  { name: 'HANDLEIDING.md', document: dutch, messages: nl },
  { name: 'HANDLEIDING.en.md', document: english, messages: en },
  { name: 'TESTPLAN.md', document: testPlan, messages: nl },
])('$name', ({ document, messages }) => {
  const chapters = document
    .split(/^## /m)
    .filter((chapter) => !NOT_BUILT.some((title) => chapter.startsWith(title)))
    .join('')

  it('only has bold text that is exactly in the interface', () => {
    const texts = new Set(Object.values(messages).map(straight))
    const quoted = [...chapters.matchAll(/\*\*(.+?)\*\*/g)].map((match) => match[1]!)
    expect(quoted.length).toBeGreaterThan(20)
    expect(quoted.filter((text) => !texts.has(text))).toEqual([])
  })
})
