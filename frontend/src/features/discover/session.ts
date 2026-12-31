import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useLayoutEffect, useState, type RefObject } from 'react'
import { useLocation } from 'react-router-dom'

import { DISCOVER, type FeedFilters, type FeedStatus, type FeedView } from '../../api/discover'

interface Session {
  filters: FeedFilters
  /** The list shows what was known at this time, so it never moves while reading. */
  asOf: string
}

const start = (filters: FeedFilters): Session => ({ filters, asOf: new Date().toISOString() })

// Survives a visit to a video, so the user comes back to the same place in the same list.
let remembered: Session | null = null
let scrollTop = 0
let openedVideo: string | null = null
let changedAt: number | null = null

/** YouTube data may be shown for 30 days at most, also in a window that is never closed. */
const MAX_AGE_MS = 24 * 3_600_000
const CHECK_MS = 10 * 60_000
const isOld = ({ asOf }: Session) => Date.now() - Date.parse(asOf) > MAX_AGE_MS

/** The user changed what the feed is made of, so show the next sync without asking. */
export function feedChanged(since = Date.now()) {
  changedAt = since
}

/** Start with a fresh list next time, because the old one no longer fits the settings. */
export function forgetFeed() {
  remembered = null
  scrollTop = 0
  feedChanged()
}

/** Shows the result of a change (see feedChanged) as soon as its sync has ended. */
export function useShowChanges(status: FeedStatus | undefined, showNew: () => void) {
  useEffect(() => {
    if (changedAt === null || !status || status.syncing) return
    if (Date.parse(status.last_synced_at ?? '') > changedAt) {
      changedAt = null
      showNew()
    }
  }, [status, showNew])
}

/** State for the address of Discover: open it with this list. */
export const showFeed = (filters: FeedFilters) => ({ feed: filters })

export function useFeedSession(view: FeedView) {
  const queries = useQueryClient()
  const { key, state } = useLocation()
  const asked = (state as { feed?: FeedFilters } | null)?.feed
  const [session, setSession] = useState(() =>
    asked ? start(asked) : (remembered ?? start({ view })),
  )
  // The screen can be open already, below the dialog for a link.
  const [shownFor, setShownFor] = useState(key)
  if (shownFor !== key) {
    setShownFor(key)
    if (asked) setSession(start(asked))
  }
  useEffect(() => {
    remembered = session
    const renew = () => {
      if (!isOld(session)) return
      setSession(start(session.filters))
      void queries.invalidateQueries({ queryKey: DISCOVER })
    }
    renew()
    const timer = window.setInterval(renew, CHECK_MS)
    // Timers stand still while the computer sleeps.
    document.addEventListener('visibilitychange', renew)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', renew)
    }
  }, [session, queries])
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

export const rememberOpened = (videoId: string) => {
  openedVideo = videoId
}

/** Back from a video: continue at its card, instead of at the top of the screen. */
export function useReturnToCard() {
  useEffect(() => {
    const id = openedVideo
    openedVideo = null
    if (id && document.activeElement === document.body) {
      document.getElementById(`video-${id}`)?.focus({ preventScroll: true })
    }
  }, [])
}
