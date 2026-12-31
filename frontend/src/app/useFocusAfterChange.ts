import { useLayoutEffect, useRef, type FocusEvent } from 'react'

/**
 * Keeps the keyboard in a part of the screen when the focused button disappears, for
 * example because "Approve" makes place for "Export". Without this the focus falls
 * back to the start of the page. Spread the result on the element around the buttons.
 */
export function useFocusAfterChange<T extends HTMLElement>(
  next = 'a[href], button:not(:disabled)',
) {
  const ref = useRef<T>(null)
  const last = useRef<Element | null>(null)

  // After every render: only then is it known what is gone.
  useLayoutEffect(() => {
    if (!last.current || last.current.isConnected) return
    last.current = null
    if (document.activeElement === document.body) {
      ref.current?.querySelector<HTMLElement>(next)?.focus()
    }
  })

  return {
    ref,
    onFocus: (event: FocusEvent) => {
      last.current = event.target
    },
    onBlur: () => {
      last.current = null
    },
  }
}
