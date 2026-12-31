import { useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type ReactNode,
} from 'react'

import {
  cancelDownload,
  checkForUpdate,
  downloadUpdate,
  installUpdate,
  type AvailableUpdate,
} from '../../api/bridge'
import { useSettings, type Settings } from '../../api/settings'
import { getHealth } from '../../api/system'
import { isWorking, runYtdlp, useWorkWatch, useYtdlp, YTDLP } from '../../api/updates'
import { canCheck, isDue, offered, reduce, type Phase } from './updateFlow'

interface AppUpdates {
  phase: Phase
  check: (options?: { quiet: boolean }) => Promise<void>
  download: (update: AvailableUpdate, options?: { quiet: boolean }) => Promise<void>
  cancel: () => void
  install: () => Promise<void>
  /** Install once nothing is running anymore, or do not wait for that after all. */
  wait: (waiting: boolean) => void
  /** Do again what went wrong. */
  retry: () => Promise<void>
  /** Whether the pop-up is open. Everything goes on when it is closed. */
  isOpen: boolean
  /** Opens the pop-up, and starts the download if that was not done yet. */
  open: () => void
  close: () => void
}

const Context = createContext<AppUpdates | null>(null)

/**
 * Holds the app update for the whole app: a download goes on when the user closes the
 * pop-up, and the automatic checks do not depend on any screen.
 */
export function UpdatesProvider({ children }: { children: ReactNode }) {
  const settings = useSettings().data
  const channel = settings?.updates.channel
  const [phase, dispatch] = useReducer(reduce, { name: 'idle' })
  const [isOpen, setOpen] = useState(false)
  const currentChannel = useRef(channel)
  /** A cancelled download can still answer. Only the last one counts. */
  const downloads = useRef(0)

  // A layout effect, because the automatic check of the new channel must come after it.
  useLayoutEffect(() => {
    const previous = currentChannel.current
    currentChannel.current = channel
    if (!previous || previous === channel) return
    // The shell forgets the old update once it has checked the new channel.
    downloads.current += 1
    void cancelDownload().catch(() => undefined)
    dispatch({ type: 'reset' })
  }, [channel])

  const check = useCallback(
    async (options?: { quiet: boolean }) => {
      if (!channel) return
      dispatch({ type: 'check' })
      try {
        const update = await checkForUpdate(channel)
        if (currentChannel.current === channel) dispatch({ type: 'checked', update })
      } catch (error) {
        if (currentChannel.current !== channel) return
        dispatch({ type: 'failed', during: 'check', code: String(error), quiet: options?.quiet })
      }
    },
    [channel],
  )

  const download = useCallback(async (update: AvailableUpdate, options?: { quiet: boolean }) => {
    const own = ++downloads.current
    const report: typeof dispatch = (action) => {
      if (downloads.current === own) dispatch(action)
    }
    report({ type: 'download', update })
    try {
      await downloadUpdate((progress) => report({ type: 'progress', ...progress }))
      report({ type: 'downloaded' })
    } catch (error) {
      report({ type: 'failed', during: 'download', code: String(error), quiet: options?.quiet })
    }
  }, [])

  const cancel = useCallback(() => {
    downloads.current += 1
    dispatch({ type: 'cancelled' })
    void cancelDownload().catch(() => undefined)
  }, [])

  const install = useCallback(async () => {
    try {
      const { busy, work } = await getHealth()
      if (busy) {
        return dispatch({ type: 'hold', hold: { reason: 'working', work, waiting: false } })
      }
    } catch {
      return dispatch({ type: 'hold', hold: { reason: 'unknown' } })
    }
    dispatch({ type: 'install' })
    try {
      await installUpdate()
    } catch (error) {
      dispatch({ type: 'failed', during: 'install', code: String(error) })
    }
  }, [])

  const wait = useCallback((waiting: boolean) => dispatch({ type: 'wait', waiting }), [])

  const retry = useCallback(async () => {
    if (phase.name !== 'error') return
    // The shell knows another update by now, so look which one.
    if (phase.code === 'nothing_to_install') return check()
    if (phase.during === 'install') return install()
    if (phase.during === 'check' || !phase.update) return check()
    await download(phase.update)
  }, [phase, install, check, download])

  const hold = phase.name === 'downloaded' ? phase.hold : null
  useWorkWatch(hold !== null, (working) => {
    if (working) return
    // The message goes away by itself, and the user who chose to wait gets the update.
    dispatch({ type: 'hold', hold: null })
    if (hold?.reason !== 'working' || !hold.waiting) return
    setOpen(true)
    void install()
  })

  const update = offered(phase)
  const isNew =
    phase.name === 'available' ||
    phase.name === 'checking' ||
    (phase.name === 'error' && phase.during === 'check')
  const open = useCallback(() => {
    setOpen(true)
    if (update && isNew) void download(update)
  }, [update, isNew, download])
  const close = useCallback(() => setOpen(false), [])
  // Or the pop-up would come back by itself with the next update.
  useEffect(() => {
    if (!update) setOpen(false)
  }, [update])

  const value = useMemo(
    () => ({ phase, check, download, cancel, install, wait, retry, isOpen, open, close }),
    [phase, check, download, cancel, install, wait, retry, isOpen, open, close],
  )
  return (
    <Context.Provider value={value}>
      {settings && <AutomaticUpdates settings={settings} updates={value} />}
      {children}
    </Context.Provider>
  )
}

export function useAppUpdates(): AppUpdates {
  const value = useContext(Context)
  if (!value) throw new Error('UpdatesProvider is missing')
  return value
}

const HOUR_MS = 60 * 60 * 1000

/** Counts the hours. A timer of a whole day would drift when the computer sleeps. */
function useHours(): number {
  const [hours, setHours] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setHours((value) => value + 1), HOUR_MS)
    return () => clearInterval(timer)
  }, [])
  return hours
}

/** Checks at the start and daily, and downloads if the user wants that. Never installs the app. */
function AutomaticUpdates({ settings, updates }: { settings: Settings; updates: AppUpdates }) {
  const { auto_check: autoCheck, auto_download: autoDownload, channel } = settings.updates
  const hours = useHours()
  const { phase, check, download } = updates
  const lastAppCheck = useRef<{ at: number; channel: string } | null>(null)
  const startedDownload = useRef<AvailableUpdate | null>(null)

  useEffect(() => {
    const last = lastAppCheck.current
    const due = last?.channel !== channel || isDue(last.at, Date.now())
    if (!autoCheck || !canCheck(phase) || !due) return
    lastAppCheck.current = { at: Date.now(), channel }
    void check({ quiet: true })
  }, [autoCheck, channel, phase, check, hours])

  useEffect(() => {
    if (!autoCheck || !autoDownload || phase.name !== 'available') return
    // React may show this phase again before it handles the start of the download.
    // The same update must not start twice; the next check brings a new object.
    if (startedDownload.current === phase.update) return
    startedDownload.current = phase.update
    void download(phase.update, { quiet: true })
  }, [autoCheck, autoDownload, phase, download])

  useAutomaticYtdlp(autoCheck && settings.imports.youtube_enabled, autoDownload, hours)
  return null
}

function useAutomaticYtdlp(autoCheck: boolean, autoUpdate: boolean, hours: number) {
  const queries = useQueryClient()
  const { data: ytdlp } = useYtdlp(autoCheck)
  // A check that finds nothing new still has to lead to the next step.
  const [actions, setActions] = useState(0)
  const lastCheck = useRef<number | null>(null)
  const attempted = useRef<string | null>(null)

  useEffect(() => {
    if (!autoCheck || ytdlp?.state !== 'idle') return
    // Failures show on the update screen. Nobody asked for this, so no message here.
    const run = (action: 'check' | 'update') =>
      runYtdlp(action)
        .catch(() => undefined)
        .then(() => queries.invalidateQueries({ queryKey: YTDLP }))
        .then(() => setActions((count) => count + 1))

    // PyPI gets at most one automatic question a day, also when the app starts more often
    // (docs/PRIVACY.md). After a failed check there is no time, only our own attempt.
    const checked = ytdlp.checked_at ? Date.parse(ytdlp.checked_at) : null
    if (isDue(lastCheck.current, Date.now()) && isDue(checked, Date.now())) {
      lastCheck.current = Date.now()
      void run('check')
      return
    }
    if (!autoUpdate || !ytdlp.update_available || ytdlp.rejected) return
    if (attempted.current === ytdlp.latest) return
    void isWorking()
      .then((working) => {
        // Busy: the next hour brings another chance.
        if (working) return
        attempted.current = ytdlp.latest
        return run('update')
      })
      .catch(() => undefined)
  }, [autoCheck, autoUpdate, ytdlp, actions, queries, hours])
}
