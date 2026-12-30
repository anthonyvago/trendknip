import { useLayoutEffect, type RefObject } from 'react'

const positions = new Map<string, number>()

/**
 * Come back to the same place in a list after a visit to another screen. `ready` turns
 * true once the list is there: an empty screen cannot scroll.
 */
export function useRememberedScroll(
  name: string,
  ref: RefObject<HTMLElement | null>,
  ready: boolean,
) {
  useLayoutEffect(() => {
    const screen = ref.current?.closest('main')
    if (!screen || !ready) return
    screen.scrollTop = positions.get(name) ?? 0
    return () => void positions.set(name, screen.scrollTop)
  }, [name, ref, ready])
}
