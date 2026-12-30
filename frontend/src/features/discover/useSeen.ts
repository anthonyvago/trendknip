import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef } from 'react'

import { clearNew, sendSeen } from '../../api/discover'

const VISIBLE_PART = 0.6
const VISIBLE_MS = 1_000
const BATCH_MS = 2_000

/**
 * Marks new videos as seen once most of the card was in view for a second.
 * The label itself stays until the user leaves the list, so nothing changes
 * under the reader's eyes. Returns a function that starts watching a card.
 */
export function useSeen() {
  const queries = useQueryClient()
  const observer = useRef<IntersectionObserver | null>(null)
  const cards = useRef(new Map<Element, string>())

  useEffect(() => {
    const watched = cards.current
    const seen = new Set<string>()
    const unsent = new Set<string>()
    const timers = new Map<Element, number>()
    let batch: number | undefined

    const flush = () => {
      window.clearTimeout(batch)
      batch = undefined
      if (!unsent.size) return
      // Losing this only means the label shows once more.
      sendSeen([...unsent]).catch(() => undefined)
      unsent.clear()
    }
    const markSeen = (card: Element) => {
      const id = watched.get(card)
      if (!id || seen.has(id)) return
      seen.add(id)
      unsent.add(id)
      batch ??= window.setTimeout(flush, BATCH_MS)
    }

    const watcher = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          window.clearTimeout(timers.get(target))
          if (isIntersecting) {
            timers.set(target, window.setTimeout(() => markSeen(target), VISIBLE_MS))
          }
        }
      },
      { threshold: VISIBLE_PART },
    )
    observer.current = watcher
    watched.forEach((_id, card) => watcher.observe(card))

    return () => {
      observer.current = null
      watcher.disconnect()
      timers.forEach((timer) => window.clearTimeout(timer))
      flush()
      if (seen.size) clearNew(queries, seen)
    }
  }, [queries])

  return useCallback((id: string, card: Element) => {
    cards.current.set(card, id)
    observer.current?.observe(card)
    return () => {
      cards.current.delete(card)
      observer.current?.unobserve(card)
    }
  }, [])
}
