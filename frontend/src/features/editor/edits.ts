/**
 * All changes to the clips of one project, as pure functions: what is saved, what
 * still has to be saved, and the history for undo and redo.
 */
import type { Clip, ClipEdits } from '../../api/clips'

export type Edits = Partial<ClipEdits>

interface Change {
  clipId: string
  before: Edits
  after: Edits
}

interface Step {
  /** One clip, or several that were changed together. */
  changes: readonly Change[]
  at: number
  /** A run of small steps, such as typing or a slider, becomes one step. */
  continuous: boolean
}

export interface EditState {
  /** As the backend knows them. */
  clips: readonly Clip[]
  /** On their way to the backend. */
  sending: Readonly<Record<string, Edits>>
  unsaved: Readonly<Record<string, Edits>>
  errors: Readonly<Record<string, unknown>>
  past: readonly Step[]
  future: readonly Step[]
}

export const emptyState: EditState = {
  clips: [],
  sending: {},
  unsaved: {},
  errors: {},
  past: [],
  future: [],
}

const MAX_STEPS = 200
const CONTINUOUS_MS = 1000

const without = <T>(record: Readonly<Record<string, T>>, key: string) =>
  Object.fromEntries(Object.entries(record).filter(([name]) => name !== key))

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

const pick = (clip: Clip, fields: Edits): Edits =>
  Object.fromEntries(Object.keys(fields).map((key) => [key, clip[key as keyof ClipEdits]]))

/** Only an export gives a clip the status `exported`. Undo goes back to what the user chose. */
const choosable = (edits: Edits): Edits =>
  edits.status === 'exported' ? { ...edits, status: 'kept' } : edits

/** A clip with every change, saved or not. */
export function withEdits(state: EditState, clip: Clip): Clip {
  const { [clip.id]: sending } = state.sending
  const { [clip.id]: unsaved } = state.unsaved
  return sending || unsaved ? { ...clip, ...sending, ...unsaved } : clip
}

const currentClip = (state: EditState, id: string) => {
  const saved = state.clips.find((clip) => clip.id === id)
  return saved && withEdits(state, saved)
}

const change = (state: EditState, id: string, edits: Edits): EditState => ({
  ...state,
  unsaved: { ...state.unsaved, [id]: { ...state.unsaved[id], ...edits } },
})

export function edit(
  state: EditState,
  clipId: string,
  after: Edits,
  { now, continuous = false }: { now: number; continuous?: boolean },
): EditState {
  const clip = currentClip(state, clipId)
  if (!clip) return state
  const before = pick(clip, after)
  if (same(before, pick({ ...clip, ...after }, after))) return state

  const last = state.past.at(-1)
  const [previous] = last?.changes ?? []
  const extendsLast =
    continuous &&
    last?.continuous &&
    previous?.clipId === clipId &&
    state.future.length === 0 &&
    now - last.at < CONTINUOUS_MS &&
    same(Object.keys(previous.after), Object.keys(after))
  const step: Step = {
    changes: [{ clipId, before: extendsLast ? previous.before : choosable(before), after }],
    at: now,
    continuous,
  }
  const past = [...(extendsLast ? state.past.slice(0, -1) : state.past), step].slice(-MAX_STEPS)
  return { ...change(state, clipId, after), past, future: [] }
}

/** Changes to several clips, as one step. A clip that already is like that stays as it is. */
export function editAll(
  state: EditState,
  wanted: readonly { clipId: string; edits: Edits }[],
  now: number,
): EditState {
  const changes = wanted.flatMap(({ clipId, edits: after }): Change[] => {
    const clip = currentClip(state, clipId)
    if (!clip) return []
    const before = choosable(pick(clip, after))
    return same(before, pick({ ...clip, ...after }, after)) ? [] : [{ clipId, before, after }]
  })
  if (!changes.length) return state
  const past = [...state.past, { changes, at: now, continuous: false }].slice(-MAX_STEPS)
  return {
    ...changes.reduce((next, { clipId, after }) => change(next, clipId, after), state),
    past,
    future: [],
  }
}

interface Travelled {
  state: EditState
  /** Which clips changed, so the interface can show one. */
  clipIds: string[]
}

const idsOf = (step: Step) => step.changes.map(({ clipId }) => clipId)

export function undo(state: EditState): Travelled | null {
  const step = state.past.at(-1)
  if (!step) return null
  const changed = step.changes.reduce((next, one) => change(next, one.clipId, one.before), state)
  return {
    state: { ...changed, past: state.past.slice(0, -1), future: [step, ...state.future] },
    clipIds: idsOf(step),
  }
}

export function redo(state: EditState): Travelled | null {
  const step = state.future[0]
  if (!step) return null
  const changed = step.changes.reduce((next, one) => change(next, one.clipId, one.after), state)
  return {
    state: { ...changed, past: [...state.past, step], future: state.future.slice(1) },
    clipIds: idsOf(step),
  }
}

export function startSaving(state: EditState, id: string): EditState {
  const edits = state.unsaved[id]
  if (!edits) return state
  return {
    ...state,
    sending: { ...state.sending, [id]: edits },
    unsaved: without(state.unsaved, id),
    errors: without(state.errors, id),
  }
}

export const saved = (state: EditState, clip: Clip): EditState => ({
  ...state,
  clips: state.clips.map((other) => (other.id === clip.id ? clip : other)),
  sending: without(state.sending, clip.id),
})

/** Put the changes back, below anything newer, so that nothing is lost. */
export const savingFailed = (state: EditState, id: string, error: unknown): EditState => ({
  ...state,
  sending: without(state.sending, id),
  unsaved: { ...state.unsaved, [id]: { ...state.sending[id], ...state.unsaved[id] } },
  errors: { ...state.errors, [id]: error },
})

/** Take in a fresh list. History of clips that no longer exist is dropped. */
export function receive(state: EditState, clips: readonly Clip[]): EditState {
  const known = new Set(clips.map((clip) => clip.id))
  const keep = <T>(record: Readonly<Record<string, T>>) =>
    Object.fromEntries(Object.entries(record).filter(([id]) => known.has(id)))
  const keepSteps = (steps: readonly Step[]) =>
    steps
      .map((step) => ({ ...step, changes: step.changes.filter((one) => known.has(one.clipId)) }))
      .filter((step) => step.changes.length > 0)
  return {
    clips,
    sending: keep(state.sending),
    unsaved: keep(state.unsaved),
    errors: keep(state.errors),
    past: keepSteps(state.past),
    future: keepSteps(state.future),
  }
}

export type SaveStatus = 'saved' | 'saving' | 'failed'

export function saveStatus(state: EditState): SaveStatus {
  if (Object.keys(state.errors).length) return 'failed'
  const busy = Object.keys(state.sending).length + Object.keys(state.unsaved).length
  return busy ? 'saving' : 'saved'
}
