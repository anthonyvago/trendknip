import { describe, expect, it } from 'vitest'

import {
  edit,
  editAll,
  emptyState,
  receive,
  redo,
  saved,
  saveStatus,
  savingFailed,
  startSaving,
  undo,
  withEdits,
  type EditState,
} from './edits'
import { makeClip } from './testData'

const start = receive(emptyState, [makeClip('a'), makeClip('b')])
const clipOf = (state: EditState, id: string) =>
  withEdits(state, state.clips.find((clip) => clip.id === id)!)

const approve = (ids: string[]) =>
  ids.map((clipId) => ({ clipId, edits: { status: 'kept' as const } }))

describe('undo and redo', () => {
  it('never asks the backend for the status that only an export gives', () => {
    const exported = receive(emptyState, [makeClip('a', { status: 'exported' })])
    const rejected = edit(exported, 'a', { status: 'discarded' }, { now: 0 })
    expect(undo(rejected)!.state.unsaved.a).toEqual({ status: 'kept' })
  })

  it('steps back and forward across clips and tells which clip changed', () => {
    let state = edit(start, 'a', { status: 'kept' }, { now: 0 })
    state = edit(state, 'b', { title: 'Nieuw' }, { now: 1 })

    const first = undo(state)!
    expect(first.clipIds).toEqual(['b'])
    expect(clipOf(first.state, 'b').title).toBe('Titel')
    expect(clipOf(first.state, 'a').status).toBe('kept')

    const second = undo(first.state)!
    expect(clipOf(second.state, 'a').status).toBe('candidate')
    expect(undo(second.state)).toBeNull()

    const again = redo(redo(second.state)!.state)!.state
    expect(clipOf(again, 'a').status).toBe('kept')
    expect(clipOf(again, 'b').title).toBe('Nieuw')
    expect(redo(again)).toBeNull()
  })

  it('approves several clips as one step, and leaves exported clips alone', () => {
    const three = receive(emptyState, [
      makeClip('a'),
      makeClip('b', { status: 'discarded' }),
      makeClip('c', { status: 'exported' }),
    ])
    const approved = editAll(three, approve(['a', 'b', 'c']), 0)
    expect(approved.unsaved).toEqual({ a: { status: 'kept' }, b: { status: 'kept' } })
    expect(approved.past).toHaveLength(1)

    const undone = undo(approved)!
    expect(undone.clipIds).toEqual(['a', 'b'])
    expect(clipOf(undone.state, 'a').status).toBe('candidate')
    expect(clipOf(undone.state, 'b').status).toBe('discarded')
    expect(clipOf(redo(undone.state)!.state, 'b').status).toBe('kept')

    expect(editAll(approved, approve(['a', 'b']), 1)).toBe(approved)
    // A clip that is gone does not take the step of the others along.
    expect(undo(receive(approved, [makeClip('a')]))!.clipIds).toEqual(['a'])
  })

  it('forgets what was undone after a new edit', () => {
    const undone = undo(edit(start, 'a', { status: 'kept' }, { now: 0 }))!.state
    expect(edit(undone, 'a', { status: 'discarded' }, { now: 1 }).future).toEqual([])
  })

  it('makes one step of typing, but not after a pause', () => {
    const type = (state: EditState, title: string, now: number) =>
      edit(state, 'a', { title }, { now, continuous: true })
    const quick = type(type(start, 'N', 0), 'Ni', 200)
    expect(quick.past).toHaveLength(1)
    expect(clipOf(undo(quick)!.state, 'a').title).toBe('Titel')
    expect(type(quick, 'Nie', 5000).past).toHaveLength(2)
  })

  it('ignores an edit that changes nothing', () => {
    expect(edit(start, 'a', { title: 'Titel' }, { now: 0 })).toBe(start)
  })
})

describe('saving', () => {
  it('keeps edits made while an earlier one is being saved', () => {
    let state = edit(start, 'a', { title: 'Een' }, { now: 0 })
    state = startSaving(state, 'a')
    state = edit(state, 'a', { status: 'kept' }, { now: 1 })
    state = saved(state, makeClip('a', { title: 'Een' }))
    expect(clipOf(state, 'a')).toMatchObject({ title: 'Een', status: 'kept' })
    expect(saveStatus(state)).toBe('saving')
  })

  it('loses nothing when saving fails, and prefers the newest value', () => {
    let state = edit(start, 'a', { title: 'Oud', ratio: '1:1' }, { now: 0 })
    state = startSaving(state, 'a')
    state = edit(state, 'a', { title: 'Nieuw' }, { now: 1 })
    state = savingFailed(state, 'a', 'offline')
    expect(state.unsaved.a).toEqual({ title: 'Nieuw', ratio: '1:1' })
    expect(saveStatus(state)).toBe('failed')
  })

  it('keeps unsaved edits when the list is loaded again, and drops removed clips', () => {
    let state = edit(start, 'a', { title: 'Nieuw' }, { now: 0 })
    state = edit(state, 'b', { title: 'Weg' }, { now: 1 })
    state = receive(state, [makeClip('a', { score: 12 })])
    expect(clipOf(state, 'a')).toMatchObject({ title: 'Nieuw', score: 12 })
    expect(state.past.flatMap((step) => step.changes.map((one) => one.clipId))).toEqual(['a'])
    expect(state.unsaved.b).toBeUndefined()
  })
})
