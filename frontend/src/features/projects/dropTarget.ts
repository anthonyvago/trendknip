import { useEffect, useRef, useSyncExternalStore } from 'react'

import type { VideoFile } from './useAddVideos'

interface DropTarget {
  onDrop: (files: VideoFile[]) => void
  /** Shown while files are above the window. */
  text: string
}

let target: DropTarget | null = null
const listeners = new Set<() => void>()
const setTarget = (next: DropTarget | null) => {
  target = next
  listeners.forEach((listener) => listener())
}

/** While this screen is open, dropped files are for it, instead of new projects. */
export function useDropTarget(onDrop: DropTarget['onDrop'], text: string) {
  const latest = useRef(onDrop)
  useEffect(() => {
    latest.current = onDrop
  })
  useEffect(() => {
    const own: DropTarget = { onDrop: (files) => latest.current(files), text }
    setTarget(own)
    return () => {
      if (target === own) setTarget(null)
    }
  }, [text])
}

export const useCurrentDropTarget = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => void listeners.delete(listener)
    },
    () => target,
  )
