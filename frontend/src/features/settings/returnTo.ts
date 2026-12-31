import { useLocation } from 'react-router-dom'

/** Navigation state for a link to the settings, so they can offer a way back. */
export function useReturnState() {
  const { pathname, search } = useLocation()
  return { returnTo: pathname + search }
}

/** The screen that sent the user to the settings, if any. */
export function useReturnTo(): string | null {
  const state = useLocation().state as { returnTo?: unknown } | null
  return typeof state?.returnTo === 'string' ? state.returnTo : null
}
