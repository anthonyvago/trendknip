import { describe, expect, it } from 'vitest'

import { makeWords } from './testData'
import { titleProblem } from './titles'

const story = makeWords(
  (
    'My grandfather bought a painting. For years we laughed at it. ' +
    'Then a museum called. The painting was worth eleven million euros. We still laugh.'
  ).split(' '),
)
const point = story.findIndex(({ text }) => text === 'euros.')
const clip = { start_word: 0, payoff_word: point }
const check = (title: string) => titleProblem(title, story, clip)

describe('titles', () => {
  it('sees a title that was cut off', () => {
    for (const title of ['We laughed at the', 'Waarom ik dit van', 'We laughed at…', 'First, second,']) {
      expect(check(title), title).toBe('unfinished')
    }
  })

  it('sees a title that gives away the ending', () => {
    expect(check('The painting worth eleven million euros')).toBe('reveals')
    expect(check('Eleven million!')).toBe('reveals')
    // What the clip says before the ending is no secret.
    expect(check('My grandfather bought a painting')).toBeNull()
    expect(check('Why the museum called us')).toBeNull()
  })

  it('does not guess without a known ending', () => {
    expect(titleProblem('Eleven million!', story, { ...clip, payoff_word: null })).toBeNull()
  })

  it('sees a long title', () => {
    expect(check('Grandfather laughed '.repeat(4).trim())).toBe('long')
  })
})
