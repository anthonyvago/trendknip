import { describe, expect, it } from 'vitest'

import { canCheck, isDue, isNewer, progressOf, reduce, type Action, type Phase } from './updateFlow'

const update = { version: '1.1.0', notes: null, date: null }
const run = (...actions: Action[]) => actions.reduce<Phase>(reduce, { name: 'idle' })
const downloaded = run({ type: 'download', update }, { type: 'downloaded' })

describe('app update', () => {
  it('goes from check to install', () => {
    const downloading = run({ type: 'check' }, { type: 'checked', update }, { type: 'download', update })
    expect(progressOf(downloading)).toBeNull()
    const half = reduce(downloading, { type: 'progress', received: 5, total: 10 })
    expect(progressOf(half)).toBe(0.5)
    expect(reduce(half, { type: 'downloaded' })).toEqual(downloaded)
    expect(reduce(downloaded, { type: 'install' })).toEqual({ name: 'installing', update })
  })

  it('keeps the download when running work holds the installation', () => {
    const hold = { reason: 'working', work: ['export'], waiting: false } as const
    const held = reduce(downloaded, { type: 'hold', hold: { ...hold, work: ['export'] } })
    expect(held).toEqual({ name: 'downloaded', update, hold })
    expect(canCheck(held)).toBe(false)
    expect(reduce(held, { type: 'wait', waiting: true })).toMatchObject({ hold: { waiting: true } })
    expect(reduce(held, { type: 'hold', hold: null })).toEqual(downloaded)
    expect(reduce(downloaded, { type: 'wait', waiting: true })).toBe(downloaded)
  })

  it('goes on offering the update while it looks for a newer one', () => {
    const checking = run({ type: 'check' }, { type: 'checked', update }, { type: 'check' })
    expect(checking).toEqual({ name: 'checking', update })
    const failed = { type: 'failed', during: 'check', code: 'offline' } as const
    expect(reduce(checking, { ...failed, quiet: true })).toEqual({ name: 'available', update })
    const downloading = reduce(checking, { type: 'download', update })
    expect(reduce(downloading, { type: 'checked', update: null })).toBe(downloading)
    expect(reduce(downloading, failed)).toBe(downloading)
  })

  it('only reports a failed check that someone asked for', () => {
    const failed = { type: 'failed', during: 'check', code: 'offline' } as const
    expect(run({ type: 'check' }, { ...failed, quiet: true })).toEqual({ name: 'idle' })
    expect(run({ type: 'check' }, failed)).toEqual({
      name: 'error',
      code: 'offline',
      during: 'check',
      update: null,
    })
  })

  it('checks at the start and then daily', () => {
    const day = 24 * 60 * 60 * 1000
    expect(isDue(null, 0)).toBe(true)
    expect(isDue(0, day - 1)).toBe(false)
    expect(isDue(0, day)).toBe(true)
  })

  it('compares versions as numbers', () => {
    expect(isNewer('0.10.0', '0.9.3')).toBe(true)
    expect(isNewer('0.1.1', '0.1.1')).toBe(false)
    expect(isNewer('0.1.9', '0.2.0')).toBe(false)
  })
})
