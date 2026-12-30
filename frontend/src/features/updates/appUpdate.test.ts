import { describe, expect, it } from 'vitest'

import { canCheck, hasNewYtdlp, isDue, mayAutoUpdateYtdlp, reduce, type Action, type Phase } from './appUpdate'

const update = { version: '1.1.0', notes: null, date: null }
const run = (...actions: Action[]) => actions.reduce<Phase>(reduce, { name: 'idle' })

describe('app update', () => {
  it('goes from check to install', () => {
    const downloading = run({ type: 'check' }, { type: 'checked', update }, { type: 'download', update })
    expect(downloading).toEqual({ name: 'downloading', update, progress: null })
    const half = reduce(downloading, { type: 'progress', received: 5, total: 10 })
    expect(half).toMatchObject({ progress: 0.5 })
    expect(reduce(half, { type: 'progress', received: 6, total: null })).toBe(half)
    const downloaded = reduce(half, { type: 'downloaded' })
    expect(downloaded).toEqual({ name: 'downloaded', update, blocked: null })
    expect(reduce(downloaded, { type: 'install' })).toEqual({ name: 'installing' })
  })

  it('keeps the download when a running job blocks the installation', () => {
    const blocked = run(
      { type: 'download', update },
      { type: 'downloaded' },
      { type: 'blocked', reason: 'working' },
    )
    expect(blocked).toEqual({ name: 'downloaded', update, blocked: 'working' })
    expect(canCheck(blocked)).toBe(false)
  })

  it('only reports a failed check that someone asked for', () => {
    expect(run({ type: 'check' }, { type: 'failed', code: 'check_failed', quiet: true })).toEqual({ name: 'idle' })
    expect(run({ type: 'check' }, { type: 'failed', code: 'check_failed' })).toEqual({
      name: 'error',
      code: 'check_failed',
    })
  })

  it('checks at the start and then daily', () => {
    const day = 24 * 60 * 60 * 1000
    expect(isDue(null, 0)).toBe(true)
    expect(isDue(0, day - 1)).toBe(false)
    expect(isDue(0, day)).toBe(true)
  })
})

it('does not bring back a yt-dlp version the user just left', () => {
  expect(mayAutoUpdateYtdlp({ active: '1', latest: '2', previous: null })).toBe(true)
  const rolledBack = { active: '1', latest: '2', previous: '2' }
  expect(mayAutoUpdateYtdlp(rolledBack)).toBe(false)
  expect(hasNewYtdlp(rolledBack)).toBe(true)
  expect(mayAutoUpdateYtdlp({ active: '1', latest: null, previous: null })).toBe(false)
})
