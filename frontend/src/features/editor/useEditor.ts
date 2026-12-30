import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useSyncExternalStore } from 'react'

import { clipsKey, isRendering, useClips, useExportTasks } from '../../api/clips'
import { withEdits } from './edits'
import { editorStore } from './editorStore'
import { shortcutFor, type Shortcut } from './shortcuts'

/** The clips of a project with all edits, saved or not. */
export function useEditor(jobId: string) {
  const queries = useQueryClient()
  const loaded = useClips(jobId)
  const store = editorStore(jobId)
  const state = useSyncExternalStore(store.subscribe, store.getState)

  useEffect(() => {
    if (loaded.data) store.receive(loaded.data)
  }, [store, loaded.data])

  // Save at once when the user leaves the screen or the app.
  useEffect(() => {
    const save = () => void store.saveNow()
    window.addEventListener('pagehide', save)
    document.addEventListener('visibilitychange', save)
    return () => {
      window.removeEventListener('pagehide', save)
      document.removeEventListener('visibilitychange', save)
      void store.saveNow().then(() => {
        void queries.invalidateQueries({ queryKey: clipsKey(jobId) })
        // The list of projects says how many clips are approved.
        void queries.invalidateQueries({ queryKey: ['jobs'] })
      })
    }
  }, [store, queries, jobId])

  const clips = useMemo(() => state.clips.map((clip) => withEdits(state, clip)), [state])
  return { store, state, clips, loaded }
}

/** An export changes the status and the files of a clip, so load them again when one ends. */
export function useReloadAfterExport(jobId: string) {
  const queries = useQueryClient()
  const tasks = useExportTasks()
  const rendering = tasks.data?.filter(isRendering).length ?? 0
  const before = useRef(rendering)
  useEffect(() => {
    if (rendering < before.current) {
      void queries.invalidateQueries({ queryKey: clipsKey(jobId) })
    }
    before.current = rendering
  }, [rendering, queries, jobId])
}

export function useShortcuts(actions: Record<Shortcut, () => void>) {
  const latest = useRef(actions)
  useEffect(() => {
    latest.current = actions
  })
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const shortcut = shortcutFor(event)
      if (!shortcut) return
      event.preventDefault()
      latest.current[shortcut]()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])
}
