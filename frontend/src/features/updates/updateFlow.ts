import type { AvailableUpdate } from '../../api/bridge'

type During = 'check' | 'download' | 'install'

export type Phase =
  | { name: 'idle' }
  /** `update` is the one found before. It stays on offer until the answer is there. */
  | { name: 'checking'; update: AvailableUpdate | null }
  | { name: 'current' }
  | { name: 'available'; update: AvailableUpdate }
  | { name: 'downloading'; update: AvailableUpdate; received: number; total: number | null }
  | { name: 'downloaded'; update: AvailableUpdate; hold: Hold | null }
  | { name: 'installing'; update: AvailableUpdate }
  | { name: 'error'; code: string; during: During; update: AvailableUpdate | null }

/** Why the last attempt to install did not go ahead. */
export type Hold =
  /** `waiting`: the user chose to install as soon as the work is done. */
  { reason: 'working'; work: string[]; waiting: boolean } | { reason: 'unknown' }

export type Action =
  | { type: 'check' }
  /** Another channel can have another version, so an old answer has to go. */
  | { type: 'reset' }
  | { type: 'checked'; update: AvailableUpdate | null }
  | { type: 'download'; update: AvailableUpdate }
  | { type: 'progress'; received: number; total: number | null }
  | { type: 'cancelled' }
  | { type: 'downloaded' }
  | { type: 'hold'; hold: Hold | null }
  | { type: 'wait'; waiting: boolean }
  | { type: 'install' }
  /** `quiet`: nobody asked for this, so nobody needs to hear that it failed. */
  | { type: 'failed'; during: During; code: string; quiet?: boolean }

/** The update there is something to do with, if any. */
export const offered = (phase: Phase): AvailableUpdate | null =>
  'update' in phase ? phase.update : null

const back = (update: AvailableUpdate | null): Phase =>
  update ? { name: 'available', update } : { name: 'idle' }

export function reduce(phase: Phase, action: Action): Phase {
  switch (action.type) {
    case 'check':
      return { name: 'checking', update: offered(phase) }
    case 'reset':
      return phase.name === 'installing' ? phase : { name: 'idle' }
    case 'checked':
      // The user can start the download of the update found before in the meantime.
      if (phase.name !== 'checking') return phase
      return action.update ? { name: 'available', update: action.update } : { name: 'current' }
    case 'download':
      return { name: 'downloading', update: action.update, received: 0, total: null }
    case 'progress':
      return phase.name === 'downloading'
        ? { ...phase, received: action.received, total: action.total }
        : phase
    case 'cancelled':
      return phase.name === 'downloading' ? back(phase.update) : phase
    case 'downloaded':
      return phase.name === 'downloading'
        ? { name: 'downloaded', update: phase.update, hold: null }
        : phase
    case 'hold':
      // Also when installing failed before and the user tries again.
      return phase.name === 'downloaded' || (phase.name === 'error' && phase.during === 'install')
        ? { name: 'downloaded', update: phase.update!, hold: action.hold }
        : phase
    case 'wait':
      return phase.name === 'downloaded' && phase.hold?.reason === 'working'
        ? { ...phase, hold: { ...phase.hold, waiting: action.waiting } }
        : phase
    case 'install':
      return phase.name === 'downloaded' || phase.name === 'error'
        ? { name: 'installing', update: phase.update! }
        : phase
    case 'failed': {
      const expected = { check: 'checking', download: 'downloading', install: 'installing' }
      if (phase.name !== expected[action.during]) return phase
      const update = offered(phase)
      if (action.quiet) return back(update)
      return { name: 'error', code: action.code, during: action.during, update }
    }
  }
}

/** Part of the download that is done, from 0 to 1. Null as long as the size is unknown. */
export const progressOf = (phase: Phase): number | null =>
  phase.name === 'downloading' && phase.total ? Math.min(1, phase.received / phase.total) : null

/** A new check forgets the update found before it, and with it a finished download. */
export const canCheck = ({ name }: Phase) =>
  name !== 'checking' && name !== 'downloading' && name !== 'downloaded' && name !== 'installing'

const DAY_MS = 24 * 60 * 60 * 1000

/** `last` is null at the start of the app, when a check is always due. */
export const isDue = (last: number | null, now: number) => last === null || now - last >= DAY_MS

const numbers = (version: string) => version.split('.').map(Number)

export function isNewer(version: string, than: string): boolean {
  const [a, b] = [numbers(version), numbers(than)]
  const index = a.findIndex((part, i) => part !== b[i])
  return index >= 0 && a[index]! > (b[index] ?? 0)
}
