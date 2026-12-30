import { expect, it } from 'vitest'

import { translate, type MessageKey } from '../../i18n'
import { reasonText } from './reason'

const t = (key: MessageKey) => translate('en', key)

it('translates codes and skips unknown ones', () => {
  expect(reasonText('quick:question,something_new,number', t)).toBe(
    'Asks a question. Mentions concrete numbers.',
  )
  expect(reasonText('A sentence from the model.', t)).toBe('A sentence from the model.')
})
