import type { AvailableUpdate } from '../../api/bridge'

export type Phase =
  | { name: 'idle' }
  | { name: 'checking' }
  | { name: 'current' }
  | { name: 'available'; update: AvailableUpdate }
  | { name: 'downloading'; update: AvailableUpdate; progress: number | null }
  /** `blocked` says why the last attempt to install did not go ahead. */
  | { name: 'downloaded'; update: AvailableUpdate; blocked: 'working' | 'unknown' | null }
  | { name: 'installing' }
  | { name: 'error'; code: string }

export type Action =
  | { type: 'check' }
  /** Another channel can have another version, so an old answer has to go. */
  | { type: 'reset' }
  | { type: 'checked'; update: AvailableUpdate | null }
  | { type: 'download'; update: AvailableUpdate }
  | { type: 'progress'; received: number; total: number | null }
  | { type: 'downloaded' }
  | { type: 'blocked'; reason: 'working' | 'unknown' }
  | { type: 'install' }
  /** `quiet`: nobody asked for this check, so nobody needs to hear that it failed. */
  | { type: 'failed'; code: string; quiet?: boolean }

export function reduce(phase: Phase, action: Action): Phase {
  switch (action.type) {
    case 'check':
      return { name: 'checking' }
    case 'reset':
      return phase.name === 'installing' ? phase : { name: 'idle' }
    case 'checked':
      return action.update ? { name: 'available', update: action.update } : { name: 'current' }
    case 'download':
      return { name: 'downloading', update: action.update, progress: null }
    case 'progress':
      return phase.name === 'downloading' && action.total
        ? { ...phase, progress: Math.min(1, action.received / action.total) }
        : phase
    case 'downloaded':
      return phase.name === 'downloading'
        ? { name: 'downloaded', update: phase.update, blocked: null }
        : phase
    case 'blocked':
      return phase.name === 'downloaded' ? { ...phase, blocked: action.reason } : phase
    case 'install':
      return { name: 'installing' }
    case 'failed':
      return action.quiet ? { name: 'idle' } : { name: 'error', code: action.code }
  }
}

/** A new check forgets the update found before it, and with it a finished download. */
export const canCheck = ({ name }: Phase) =>
  name !== 'checking' && name !== 'downloading' && name !== 'downloaded' && name !== 'installing'

const DAY_MS = 24 * 60 * 60 * 1000

/** `last` is null at the start of the app, when a check is always due. */
export const isDue = (last: number | null, now: number) => last === null || now - last >= DAY_MS

/** After "Previous version" the newest one is the one just left, so it stays away. */
export const hasNewYtdlp = (state: { active: string; latest: string | null }) =>
  state.latest !== null && state.latest !== state.active
export const mayAutoUpdateYtdlp = (state: {
  active: string
  latest: string | null
  previous: string | null
}) => hasNewYtdlp(state) && state.latest !== state.previous
