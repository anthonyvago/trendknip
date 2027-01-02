import { patchClip, type Clip } from '../../api/clips'
import { ApiError } from '../../api/client'
import * as edits from './edits'
import type { Edits, EditState } from './edits'

const SAVE_DELAY_MS = 600
const RETRY_MS = 5000

type Patch = (id: string, edits: Edits) => Promise<Clip>

/**
 * Keeps the edits of one project and saves them. It outlives the screen: changes
 * that could not be saved yet are still there, and still being saved, after the
 * user looked at another part of the app.
 */
export class EditorStore {
  private state = edits.emptyState
  private watchers = new Set<() => void>()
  private timer: ReturnType<typeof setTimeout> | undefined
  private saves = new Map<string, Promise<boolean>>()

  constructor(
    private patch: Patch = patchClip,
    private now: () => number = Date.now,
  ) {}

  subscribe = (onChange: () => void) => {
    this.watchers.add(onChange)
    return () => void this.watchers.delete(onChange)
  }

  getState = (): EditState => this.state

  private set(state: EditState) {
    if (state === this.state) return
    this.state = state
    this.watchers.forEach((notify) => notify())
  }

  receive = (clips: readonly Clip[]) => this.set(edits.receive(this.state, clips))

  edit = (clipId: string, change: Edits, continuous = false) => {
    this.set(edits.edit(this.state, clipId, change, { now: this.now(), continuous }))
    this.saveLater(SAVE_DELAY_MS)
  }

  /** Change several clips, as one step to undo. */
  editAll = (changes: readonly { clipId: string; edits: Edits }[]) => {
    this.set(edits.editAll(this.state, changes, this.now()))
    this.saveLater(SAVE_DELAY_MS)
  }

  undo = () => this.travel(edits.undo(this.state))
  redo = () => this.travel(edits.redo(this.state))

  private travel(result: ReturnType<typeof edits.undo>): string[] | null {
    if (!result) return null
    this.set(result.state)
    this.saveLater(SAVE_DELAY_MS)
    return result.clipIds
  }

  private saveLater(delay: number) {
    clearTimeout(this.timer)
    this.timer = setTimeout(() => void this.saveNow(), delay)
  }

  /** Save everything that is waiting. False when something could not be saved. */
  saveNow = async (): Promise<boolean> => {
    clearTimeout(this.timer)
    const ids = new Set([...Object.keys(this.state.unsaved), ...this.saves.keys()])
    const results = await Promise.all([...ids].map((id) => this.save(id)))
    return results.every(Boolean)
  }

  /** One request at a time per clip, so an older change never overwrites a newer one. */
  private save(id: string): Promise<boolean> {
    const running = this.saves.get(id)
    if (running) return running
    const save = this.send(id).finally(() => this.saves.delete(id))
    this.saves.set(id, save)
    return save
  }

  private async send(id: string): Promise<boolean> {
    while (this.state.unsaved[id]) {
      this.set(edits.startSaving(this.state, id))
      try {
        const clip = await this.patch(id, this.state.sending[id]!)
        // Read the state again: there may be newer edits by now.
        this.set(edits.saved(this.state, clip))
      } catch (error) {
        this.set(edits.savingFailed(this.state, id, error))
        // The backend may be restarting. Any other error stays until the user acts.
        if (error instanceof ApiError && error.status === 0) this.saveLater(RETRY_MS)
        return false
      }
    }
    return true
  }
}

const stores = new Map<string, EditorStore>()

export function editorStore(jobId: string): EditorStore {
  const store = stores.get(jobId) ?? new EditorStore()
  stores.set(jobId, store)
  return store
}
