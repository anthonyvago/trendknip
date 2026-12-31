import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { I18nProvider } from '../i18n'
import { StartScreen } from './StartScreen'

const show = (reason: string, backup: string | null = null) =>
  render(
    <I18nProvider language="en">
      <StartScreen status={{ state: 'failed', reason, backup }} />
    </I18nProvider>,
  )

it('offers another try when the backend stopped', () => {
  show('exited')
  expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy()
})

it('says what to do with data of a newer version, where trying again does not help', () => {
  show('newer_data', '/data/backups/trendknip-v7.db')
  expect(screen.getByRole('alert').textContent).toContain('Install the newer version again')
  expect(screen.getByText(/\/data\/backups\/trendknip-v7.db/)).toBeTruthy()
  expect(screen.queryByRole('button')).toBeNull()
})

it('shows no folder when there is no copy', () => {
  show('newer_data')
  expect(screen.queryByText(/before the update/)).toBeNull()
})
