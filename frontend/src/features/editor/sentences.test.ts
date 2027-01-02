import { expect, it } from 'vitest'

import { endsSentence } from './sentences'

// The same examples as in backend/tests/test_transcript_words.py.
it.each(['klaar.', 'Really?', 'stop!”', 'dus…', 'dr...', 'No.', 'I.', 'etc.'])('%s ends', (word) => {
  expect(endsSentence(word)).toBe(true)
})

it.each(['Dr.', '(prof.', 'J.', 'd.w.z.', 'bijv.', 'woord', 'en,'])('%s does not end', (word) => {
  expect(endsSentence(word)).toBe(false)
})
