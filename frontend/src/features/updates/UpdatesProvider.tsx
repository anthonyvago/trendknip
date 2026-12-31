import { useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
  type ReactNode,
} from 'react'

import { checkForUpdate, downloadUpdate, installUpdate, type AvailableUpdate } from '../../api/bridge'
import { useSettings, type Settings } from '../../api/settings'
import { isWorking, runYtdlp, useWorkWatch, useYtdlp, YTDLP } from '../../api/updates'
import { canCheck, isDue, reduce, type Phase } from './updateFlow'

interface AppUpdates {
  phase: Phase
  check: (options?: { quiet: boolean }) => Promise<void>
  download: (update: AvailableUpdate) => Promise<void>
  install: () => Promise<void>
}

const Context = createContext<AppUpdates | null>(null)

/**
 * Holds the app update for the whole app: a download goes on when the user leaves the
 * update screen, and the automatic checks do not depend on any screen.
 */
export function UpdatesProvider({ children }: { children: ReactNode }) {
  const settings = useSettings().data
  const channel = settings?.updates.channel ?? 'stable'
  const [phase, dispatch] = useReducer(reduce, { name: 'idle' })
  const currentChannel = useRef(channel)

  useEffect(() => {
    if (currentChannel.current === channel) return
    currentChannel.current = channel
    dispatch({ type: 'reset' })
  }, [channel])

  const check = useCallback(
    async (options?: { quiet: boolean }) => {
      dispatch({ type: 'check' })
      try {
        const update = await checkForUpdate(channel)
        if (currentChannel.current === channel) dispatch({ type: 'checked', update })
      } catch (error) {
        dispatch({ type: 'failed', code: String(error), quiet: options?.quiet })
      }
    },
    [channel],
  )

  const download = useCallback(async (update: AvailableUpdate) => {
    dispatch({ type: 'download', update })
    try {
      await downloadUpdate((progress) => dispatch({ type: 'progress', ...progress }))
      dispatch({ type: 'downloaded' })
    } catch (error) {
      dispatch({ type: 'failed', code: String(error) })
    }
  }, [])

  const install = useCallback(async () => {
    try {
      if (await isWorking()) return dispatch({ type: 'blocked', reason: 'working' })
    } catch {
      return dispatch({ type: 'blocked', reason: 'unknown' })
    }
    dispatch({ type: 'install' })
    try {
      await installUpdate()
    } catch (error) {
      dispatch({ type: 'failed', code: String(error) })
    }
  }, [])

  // The message goes away by itself once the work is done.
  useWorkWatch(phase.name === 'downloaded' && phase.blocked !== null, (working) =>
    dispatch({ type: 'blocked', reason: working ? 'working' : null }),
  )

  const value = useMemo(
    () => ({ phase, check, download, install }),
    [phase, check, download, install],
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
    void download(phase.update)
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
