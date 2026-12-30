import { useCallback, useEffect, useLayoutEffect, useState, type RefObject } from 'react'

import type { FeedFilters } from '../../api/discover'

interface Session {
  filters: FeedFilters
  /** The list shows what was known at this time, so it never moves while reading. */
  asOf: string
}

const start = (filters: FeedFilters): Session => ({ filters, asOf: new Date().toISOString() })

// Survives a visit to a video, so the user comes back to the same place in the same list.
let remembered: Session | null = null
let scrollTop = 0

/** Start with a fresh list next time, because the old one no longer fits the settings. */
export function forgetFeed() {
  remembered = null
  scrollTop = 0
}

export function useFeedSession() {
  const [session, setSession] = useState(() => remembered ?? start({ view: 'default' }))
  useEffect(() => {
    remembered = session
  }, [session])
  return {
    ...session,
    setFilters: (patch: Partial<FeedFilters>) =>
      setSession(({ filters }) => start({ ...filters, ...patch })),
    replaceFilters: (filters: FeedFilters) => setSession(start(filters)),
    showNew: useCallback(() => setSession(({ filters }) => start(filters)), []),
  }
}

/** Keep the scroll position of the screen around `ref` between visits. */
export function useRememberedScroll(ref: RefObject<HTMLElement | null>) {
  useLayoutEffect(() => {
    const screen = ref.current?.closest('main')
    if (!screen) return
    screen.scrollTop = scrollTop
    return () => {
      scrollTop = screen.scrollTop
    }
  }, [ref])
}
