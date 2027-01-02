/**
 * Everything the interface asks from the desktop shell. In a normal browser,
 * used for development and interface tests, it connects to `trendknip.server --dev`.
 */
import { invoke, isTauri } from '@tauri-apps/api/core'
import { listen } from '@tauri-apps/api/event'

export type BackendStatus =
  | { state: 'starting' }
  | { state: 'ready'; baseUrl: string; token: string }
  | { state: 'failed'; reason: string; backup?: string | null }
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

/**
 * With background mode on, closing the window leaves the app in the system tray.
 * The labels are the texts of the menu there.
 */
export const setBackgroundMode = (
  enabled: boolean,
  labels: { open: string; quit: string; failed: string },
) =>
  isDesktop ? invoke<void>('set_background_mode', { enabled, labels }) : Promise.resolve()

export type CloseAnswer = 'asking' | 'close' | 'background' | 'finished'

/** The user wants to close the app. It closes by itself when no answer comes. */
export function onCloseRequested(onRequest: () => void): () => void {
  if (!isDesktop) return () => undefined
  const stop = listen('close-requested', onRequest)
  return () => void stop.then((unlisten) => unlisten())
}

/** `background` fails when there is no system tray. */
export const answerClose = (
  answer: CloseAnswer,
  labels: { open: string; quit: string; failed: string },
) => invoke<void>('close_answer', { answer, labels })

export const checkForUpdate = (channel: UpdateChannel) =>
  isDesktop
    ? invoke<AvailableUpdate | null>('update_check', { channel })
    : Promise.reject('not_configured')

/** Stops a running download. Does nothing when there is none. */
export const cancelDownload = () =>
  isDesktop ? invoke<void>('update_cancel') : Promise.resolve()

export const installUpdate = () => invoke<void>('update_install')

export async function downloadUpdate(onProgress: (progress: UpdateProgress) => void) {
  const stop = await listen<UpdateProgress>('update-progress', (event) => onProgress(event.payload))
  try {
    await invoke<void>('update_download')
  } finally {
    stop()
  }
}

export interface FileFilter {
  name: string
  extensions: string[]
}

/*
 * System dialogs. Outside the desktop app they fall back to a prompt for a path,
 * which interface tests answer with Playwright's dialog handler.
 */
export async function pickFile(filters: FileFilter[]): Promise<string | null> {
  if (!isDesktop) return window.prompt('Path of the file')
  const { open } = await import('@tauri-apps/plugin-dialog')
  return open({ multiple: false, directory: false, filters })
}

/** The same for one or more files. The prompt of a browser takes them with | in between. */
export async function pickFiles(filters: FileFilter[]): Promise<string[]> {
  if (!isDesktop) return window.prompt('Paths of the files')?.split('|') ?? []
  const { open } = await import('@tauri-apps/plugin-dialog')
  return (await open({ multiple: true, directory: false, filters })) ?? []
}

export async function pickFolder(): Promise<string | null> {
  if (!isDesktop) return window.prompt('Path of the folder')
  const { open } = await import('@tauri-apps/plugin-dialog')
  return open({ multiple: false, directory: true })
}

export async function pickSavePath(name: string, filters: FileFilter[]): Promise<string | null> {
  if (!isDesktop) return window.prompt('Path to save to', name)
  const { save } = await import('@tauri-apps/plugin-dialog')
  return save({ defaultPath: name, filters })
}

/** Show a file in Finder or Explorer. */
export async function reveal(path: string): Promise<void> {
  if (!isDesktop) return
  const { revealItemInDir } = await import('@tauri-apps/plugin-opener')
  await revealItemInDir(path)
}

/** Open a page in the user's browser. Allowed sites are listed in capabilities/main.json. */
export async function openExternal(url: string): Promise<void> {
  if (!isDesktop) {
    window.open(url, '_blank', 'noopener')
    return
  }
  const { openUrl } = await import('@tauri-apps/plugin-opener')
  await openUrl(url)
}

/** Open the calendar of a Postiz server, which can have any address. */
export async function openPostizCalendar(url: string): Promise<void> {
  if (!isDesktop) return openExternal(url)
  await invoke('open_postiz', { address: url })
}

/** Files dragged over and dropped on the window. Browsers do not reveal paths, so desktop only. */
export function onFileDrag({
  onOver,
  onDrop,
}: {
  onOver: (over: boolean) => void
  onDrop: (paths: string[]) => void
}): () => void {
  if (!isDesktop) return () => undefined
  const stop = import('@tauri-apps/api/webview').then(({ getCurrentWebview }) =>
    getCurrentWebview().onDragDropEvent(({ payload }) => {
      // Without paths something else is dragged, such as text.
      if (payload.type === 'enter') onOver(payload.paths.length > 0)
      if (payload.type === 'leave') onOver(false)
      if (payload.type === 'drop') onDrop(payload.paths)
    }),
  )
  return () => void stop.then((unlisten) => unlisten())
}
