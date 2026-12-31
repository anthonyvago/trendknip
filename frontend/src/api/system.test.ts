import { afterEach, expect, it, vi } from 'vitest'

import { getHealth, setLocalWork } from './system'

afterEach(() => {
  setLocalWork('import', false)
  vi.unstubAllGlobals()
})

const backendSays = (...work: string[]) =>
  vi.stubGlobal('fetch', async () => Response.json({ busy: work.length > 0, work }))

it('counts files that wait in this window as work, also when the backend is idle', async () => {
  backendSays()
  expect(await getHealth()).toMatchObject({ busy: false, work: [] })
  setLocalWork('import', true)
  expect(await getHealth()).toMatchObject({ busy: true, work: ['import'] })
  backendSays('import', 'export')
  expect((await getHealth()).work).toEqual(['import', 'export'])
})
