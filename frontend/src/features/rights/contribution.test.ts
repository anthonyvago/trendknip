import { expect, it } from 'vitest'

import type { Rights } from '../../api/projects'
import { translate, type MessageKey } from '../../i18n'
import { contributionText } from './contribution'

const i18n = { language: 'nl' as const, t: (key: MessageKey) => translate('nl', key) }
const rights = (basis: Rights['basis'], contribution: Rights['contribution']): Rights => ({
  basis,
  contribution,
  note: '',
  attribution: '',
  confirmed_at: '',
})

it('reminds only of an answer about a video of someone else', () => {
  expect(contributionText(rights('permission', ['voice', 'intro']), i18n)).toBe(
    'je eigen stem en je eigen introductie',
  )
  expect(contributionText(rights('permission', []), i18n)).toBe('')
  expect(contributionText(rights('permission', null), i18n)).toBeNull()
  expect(contributionText(rights('own', ['voice']), i18n)).toBeNull()
  expect(contributionText(null, i18n)).toBeNull()
})
