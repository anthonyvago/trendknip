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
  importProgress,
  importSource,
  uploadSource,
  useRefreshProjects,
  type Source,
} from '../../api/projects'

/** A path from the desktop app, or a file dropped in a browser, which has no path. */
export type VideoFile = string | File

const nameOf = (file: VideoFile) =>
  typeof file === 'string' ? (file.split(/[\\/]/).at(-1) ?? file) : file.name

/** Navigation state that asks the projects screen to let the user choose a video at once. */
export const ADD_VIDEO = 'add-video'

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
}

interface AddVideos {
  add: (files: VideoFile[], again?: boolean) => void
  adding: Adding | null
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
      try {
        added.push(
          await (typeof file === 'string'
            ? importSource(file, { importId: id, again })
            : uploadSource(file, again)),
        )
        // Shown at once: the rest of the list can take long.
        void refresh()
      } catch (error) {
        const problem = { id, file, name: nameOf(file), error, known: knownAs(error) }
        setNotAdded((others) => [...others, problem])
      }
    }
    await refresh()
    busy.current = false
    setCurrent(null)
    setTotal(0)
    if (added.length) setArrived((batches) => [...batches, added])
    // Something can have joined during the last refresh.
    if (waiting.current.length) void work()
  }, [refresh])

  const add = useCallback(
    (files: VideoFile[], again = false) => {
      if (!files.length) return
      if (!busy.current) setNotAdded([])
      waiting.current.push(...files.map((file) => ({ id: newId(), file, again })))
      setTotal((count) => count + files.length)
      void work()
    },
    [work],
  )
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
      },
      notAdded,
      dismiss,
      arrived: arrived[0] ?? null,
      answered,
    }),
    [add, current, total, progress, notAdded, dismiss, arrived, answered],
  )
  return <Context.Provider value={value}>{children}</Context.Provider>
}
