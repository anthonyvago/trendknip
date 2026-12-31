import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { ApiError } from '../api/client'
import { ErrorNote } from './ui'

const GB = 1_000_000_000

it.each([
  ['an answer', new ApiError(507, 'disk_full', '', { needed_bytes: 2.1 * GB, free_bytes: 0.4 * GB })],
  ['a task', { error_code: 'disk_full', needed_bytes: 2.1 * GB, free_bytes: 0.4 * GB }],
])('says how much room %s needs, and where to look', (_, error) => {
  render(<ErrorNote error={error} />)

  expect(screen.getByRole('alert').textContent).toContain('Nodig: 2,1 GB. Vrij: 400 MB.')
  expect(screen.getByRole('link', { name: 'Opslag bekijken' }).getAttribute('href')).toBe(
    '#/settings/storage',
  )
})

it('has an answer without numbers too', () => {
  render(<ErrorNote error="disk_full" />)

  expect(screen.getByRole('alert').textContent).toContain('Je schijf is vol.')
  expect(screen.getByRole('link', { name: 'Opslag bekijken' })).toBeTruthy()
})

it('never blames the file for an export that failed', () => {
  render(<ErrorNote error={{ error_code: 'export_failed', needed_bytes: null, free_bytes: null }} />)

  expect(screen.getByRole('alert').textContent).toMatch(/^Deze clip kon niet worden geëxporteerd/)
  expect(screen.queryByRole('link')).toBeNull()
})
