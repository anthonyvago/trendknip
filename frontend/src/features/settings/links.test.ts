import { expect, it } from 'vitest'

import capabilities from '../../../../src-tauri/capabilities/main.json'
import { LINKS } from './links'

it('only links to sites the shell may open', () => {
  const allowed = capabilities.permissions.flatMap((permission) =>
    typeof permission === 'string' ? [] : permission.allow.map(({ url }) => url.replace('*', '')),
  )
  for (const link of Object.values(LINKS)) {
    expect(allowed.some((site) => link.startsWith(site)), link).toBe(true)
  }
})
