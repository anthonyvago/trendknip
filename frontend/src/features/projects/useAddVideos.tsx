import { useQuery } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'

import { ApiError } from '../../api/client'
import {
  cancelImport,
  deleteSource,
  importProgress,
  importSource,
  uploadSource,
  useRefreshProjects,
  type Source,
} from '../../api/projects'
import { setLocalWork } from '../../api/system'

/** A path from the desktop app, or a file dropped in a browser, which has no path. */
export type VideoFile = string | File

const nameOf = (file: VideoFile) =>
  typeof file === 'string' ? (file.split(/[\\/]/).at(-1) ?? file) : file.name

/** Navigation state that asks the projects screen to let the user choose a video at once. */
export const ADD_VIDEO = 'add-video'

let videoWanted = false

/**
 * The same question, for the end of the first start. Not in the navigation, because the
 * router applies that with a low priority: on a busy computer the app itself appears first,
 * and then the question was lost.
 */
export const wantVideo = (wanted: boolean) => {
  videoWanted = wanted
}
export const isVideoWanted = () => videoWanted

/** Whether to open the file window now. Asks only once. */
export function takeWantedVideo(): boolean {
  const wanted = videoWanted
  videoWanted = false
  return wanted
}

interface Item {
  id: string
  file: VideoFile
  /** The user wants it, although it is in the app already. */
  again: boolean
}

/** A file that was not added. */
export interface NotAdded {
  id: string
  name: string
  file: VideoFile
  error: unknown
  /** The project that has this file already. */
  known: { jobId: string | null } | null
}

interface Adding {
  name: string
  number: number
  total: number
  /** Null when it is not known. */
  progress: number | null
  cancelling: boolean
}

interface AddVideos {
  add: (files: VideoFile[], again?: boolean) => void
  adding: Adding | null
  /** Stop the file that is being copied, or the whole list. */
  cancel: (all: boolean) => void
  notAdded: NotAdded[]
  dismiss: (id: string) => void
  /** Videos that arrived together and still need an answer about their rights. */
  arrived: Source[] | null
  /** The user answered, or closed the question. */
  answered: () => void
}

const Context = createContext<AddVideos | null>(null)

export function useAddVideos() {
  const value = useContext(Context)
  if (!value) throw new Error('AddVideosProvider is missing')
  return value
}

let lastId = 0
const newId = () => `add-${Date.now()}-${++lastId}`
const POLL_MS = 500

const knownAs = (error: unknown): NotAdded['known'] =>
  error instanceof ApiError && error.code === 'already_added'
    ? { jobId: error.data.job_id as string | null }
    : null

/**
 * One list for the whole app, above the screens: files are copied one at a time, because
 * they can be many gigabytes, and go on whatever screen the user opens.
 */
export function AddVideosProvider({ children }: { children: ReactNode }) {
  const refresh = useRefreshProjects()
  const waiting = useRef<Item[]>([])
  const busy = useRef(false)
  const [current, setCurrent] = useState<(Item & { number: number }) | null>(null)
  const [total, setTotal] = useState(0)
  /** The file the user stopped. */
  const [cancelled, setCancelled] = useState<string | null>(null)
  const stop = useRef<(() => void) | null>(null)
  const [notAdded, setNotAdded] = useState<NotAdded[]>([])
  const [arrived, setArrived] = useState<Source[][]>([])

  const progress = useQuery({
    queryKey: ['importing', current?.id],
    queryFn: () => importProgress(current!.id),
    // A file from a browser arrives as a form, which has no progress here.
    enabled: typeof current?.file === 'string',
    refetchInterval: POLL_MS,
    gcTime: 0,
  }).data

  const work = useCallback(async () => {
    if (busy.current) return
    busy.current = true
    const added: Source[] = []
    let number = 0
    for (let item = waiting.current.shift(); item; item = waiting.current.shift()) {
      const { id, file, again } = item
      number++
      setCurrent({ ...item, number })
      const upload = new AbortController()
      let stopped = false
      stop.current = () => {
        stopped = true
        setCancelled(id)
        if (typeof file === 'string') void cancelImport(id).catch(() => undefined)
        else upload.abort()
      }
      try {
        const source = await (typeof file === 'string'
          ? importSource(file, { importId: id, again })
          : uploadSource(file, again, upload.signal))
        // It was ready just before the backend heard that it had to stop.
        if (stopped) await deleteSource(source.id)
        else added.push(source)
        // Shown at once: the rest of the list can take long.
        void refresh()
      } catch (error) {
        if (stopped) continue
        const problem = { id, file, name: nameOf(file), error, known: knownAs(error) }
        setNotAdded((others) => [...others, problem])
      }
    }
    stop.current = null
    await refresh()
    busy.current = false
    setCurrent(null)
    setTotal(0)
    if (added.length) setArrived((batches) => [...batches, added])
    // Something can have joined during the last refresh.
    if (waiting.current.length) void work()
    else setLocalWork('import', false)
  }, [refresh])

  const add = useCallback(
    (files: VideoFile[], again = false) => {
      if (!files.length) return
      if (!busy.current) setNotAdded([])
      waiting.current.push(...files.map((file) => ({ id: newId(), file, again })))
      setTotal((count) => count + files.length)
      // The app must not close between two files, when the backend has nothing to do.
      setLocalWork('import', true)
      void work()
    },
    [work],
  )
  const cancel = useCallback((all: boolean) => {
    if (all) waiting.current = []
    stop.current?.()
  }, [])
  const dismiss = useCallback(
    (id: string) => setNotAdded((others) => others.filter((item) => item.id !== id)),
    [],
  )
  const answered = useCallback(() => setArrived((batches) => batches.slice(1)), [])

  const value = useMemo<AddVideos>(
    () => ({
      add,
      adding: current && {
        name: nameOf(current.file),
        number: current.number,
        total: Math.max(total, current.number),
        progress: progress ?? null,
        cancelling: cancelled === current.id,
      },
      cancel,
      notAdded,
      dismiss,
      arrived: arrived[0] ?? null,
      answered,
    }),
    [add, current, total, progress, cancelled, cancel, notAdded, dismiss, arrived, answered],
  )
  return <Context.Provider value={value}>{children}</Context.Provider>
}
