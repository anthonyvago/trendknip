import { useEffect, useRef, type FocusEvent } from 'react'

/**
 * For a part of a screen whose controls come and go. When the control with the focus
 * disappears, the keyboard continues at `target`. Put `onFocus` on the part itself.
 */
export function useFocusAfterRemoval<T extends HTMLElement>() {
  const target = useRef<T>(null)
  const last = useRef<Element | null>(null)
  useEffect(() => {
    if (!last.current || last.current.isConnected) return
    last.current = null
    if (document.activeElement === document.body) target.current?.focus()
  })
  return {
    target,
    onFocus: (event: FocusEvent) => {
      last.current = event.target
    },
  }
}
