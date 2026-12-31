import { useState } from 'react'

import {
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

/** Copies files into the app, one at a time: they can be many gigabytes. */
export function useAddVideos(onAdded: (sources: Source[]) => void) {
  const refresh = useRefreshProjects()
  const [adding, setAdding] = useState<string | null>(null)
  const [failure, setFailure] = useState<{ name: string; error: unknown } | null>(null)

  const add = async (files: VideoFile[]) => {
    if (adding || !files.length) return
    setFailure(null)
    const added: Source[] = []
    for (const file of files) {
      setAdding(nameOf(file))
      try {
        added.push(await (typeof file === 'string' ? importSource(file) : uploadSource(file)))
      } catch (error) {
        setFailure({ name: nameOf(file), error })
      }
    }
    await refresh()
    setAdding(null)
    onAdded(added)
  }

  return { add, adding, failure }
}
