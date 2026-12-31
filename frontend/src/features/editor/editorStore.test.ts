import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../api/client'
import { saveStatus, type Edits } from './edits'
import { EditorStore } from './editorStore'
import { makeClip } from './testData'

beforeEach(() => void vi.useFakeTimers())
afterEach(() => void vi.useRealTimers())

function setUp() {
  let server = makeClip('a')
  const patch = vi.fn((_id: string, edits: Edits) => {
    server = { ...server, ...edits }
    return Promise.resolve(server)
  })
  const store = new EditorStore(patch)
  store.receive([server])
  return { store, patch }
}

describe('EditorStore', () => {
  it('saves a series of edits together, a moment after the last one', async () => {
    const { store, patch } = setUp()
    store.edit('a', { title: 'Een' })
    await vi.advanceTimersByTimeAsync(300)
    store.edit('a', { status: 'kept' })
    await vi.advanceTimersByTimeAsync(300)
    expect(patch).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(1000)
    expect(patch.mock.calls).toEqual([['a', { title: 'Een', status: 'kept' }]])
    expect(saveStatus(store.getState())).toBe('saved')
  })

  it('sends a later edit after the running one, never beside it', async () => {
    const { store, patch } = setUp()
    let release = () => {}
    patch.mockImplementationOnce(
      () => new Promise((resolve) => (release = () => resolve(makeClip('a', { title: 'Een' })))),
    )
    store.edit('a', { title: 'Een' })
    const saving = store.saveNow()
    store.edit('a', { title: 'Twee' })
    await vi.advanceTimersByTimeAsync(2000)
    expect(patch).toHaveBeenCalledTimes(1)
    release()
    expect(await saving).toBe(true)
    expect(patch.mock.calls[1]).toEqual(['a', { title: 'Twee' }])
  })

  it('tries again by itself when the backend does not answer', async () => {
    const { store, patch } = setUp()
    patch.mockRejectedValueOnce(new ApiError(0, 'backend_unreachable', ''))
    store.edit('a', { title: 'Een' })
    expect(await store.saveNow()).toBe(false)
    expect(saveStatus(store.getState())).toBe('failed')
    await vi.advanceTimersByTimeAsync(6000)
    expect(patch).toHaveBeenCalledTimes(2)
    expect(saveStatus(store.getState())).toBe('saved')
  })

  it('saves an undo as well', async () => {
    const { store, patch } = setUp()
    store.edit('a', { title: 'Een' })
    await store.saveNow()
    expect(store.undo()).toEqual(['a'])
    await store.saveNow()
    expect(patch.mock.lastCall).toEqual(['a', { title: 'Titel' }])
  })
})
