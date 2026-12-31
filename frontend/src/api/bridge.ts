/**
 * Everything the interface asks from the desktop shell. In a normal browser,
 * used for development and interface tests, it connects to `trendknip.server --dev`.
 */
import { invoke, isTauri } from '@tauri-apps/api/core'
import { listen } from '@tauri-apps/api/event'

export type BackendStatus =
  | { state: 'starting' }
  | { state: 'ready'; baseUrl: string; token: string }
  | { state: 'failed'; reason: string }
  | { state: 'stopped' }

export type UpdateChannel = 'stable' | 'beta'

export interface AvailableUpdate {
  version: string
  notes: string | null
  date: string | null
}

export interface UpdateProgress {
  received: number
  total: number | null
}

export const isDesktop = isTauri()

const devStatus: BackendStatus = {
  state: 'ready',
  baseUrl: import.meta.env.VITE_BACKEND_URL ?? 'http://127.0.0.1:8737',
  token: 'dev-token-not-secret',
}

/** Report the backend status now and on every change. Returns a function that stops it. */
export function watchBackend(onStatus: (status: BackendStatus) => void): () => void {
  if (!isDesktop) {
    onStatus(import.meta.env.DEV ? devStatus : { state: 'failed', reason: 'no_shell' })
    return () => undefined
  }
  let active = true
  const report = (status: BackendStatus) => active && onStatus(status)
  // Listen first, then ask: the other way around can miss a change in between.
  const stop = listen<BackendStatus>('backend-status', (event) => report(event.payload))
  void stop.then(() => invoke<BackendStatus>('backend_status')).then(report)
  return () => {
    active = false
    void stop.then((unlisten) => unlisten())
  }
}

export const restartBackend = () => invoke<void>('backend_restart')

export const checkForUpdate = (channel: UpdateChannel) =>
  isDesktop
    ? invoke<AvailableUpdate | null>('update_check', { channel })
    : Promise.reject('not_configured')

export const installUpdate = () => invoke<void>('update_install')

export async function downloadUpdate(onProgress: (progress: UpdateProgress) => void) {
  const stop = await listen<UpdateProgress>('update-progress', (event) => onProgress(event.payload))
  try {
    await invoke<void>('update_download')
  } finally {
    stop()
  }
}
