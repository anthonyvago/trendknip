import { expect, it } from 'vitest'

import capabilities from '../../../../src-tauri/capabilities/main.json'
import { LINKS } from './links'
import { PRIVACY_POLICY } from './privacyPolicy'

it('only links to sites the shell may open', () => {
  const allowed = capabilities.permissions.flatMap((permission) =>
    typeof permission === 'string' ? [] : permission.allow.map(({ url }) => url.replace('*', '')),
  )
  const inPolicy = Object.values(PRIVACY_POLICY).flatMap((text) =>
    [...text.matchAll(/\]\((https:[^)]+)\)/g)].map((match) => match[1]!),
  )
  for (const link of [...Object.values(LINKS), ...inPolicy]) {
    expect(allowed.some((site) => link.startsWith(site)), link).toBe(true)
  }
})
