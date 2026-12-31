import { useCallback, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'

import { looksLikeLink } from './url'

const PARAM = 'link'

/**
 * Whether the dialog for a link is open, and with which link. This is part of the
 * address of the screen, so the way back from the settings opens it again.
 */
export function useLinkDialog() {
  const [params, setParams] = useSearchParams()
  const link = params.get(PARAM)
  const open = useCallback(
    (text = '') => setParams({ [PARAM]: text }, { replace: true }),
    [setParams],
  )
  const close = useCallback(() => setParams({}, { replace: true }), [setParams])
  return { link, open, close }
}

/** Pasting a link anywhere on the screen, but not in a field or over a dialog. */
export function usePastedLink(onLink: (link: string) => void) {
  useEffect(() => {
    const onPaste = (event: ClipboardEvent) => {
      const text = event.clipboardData?.getData('text/plain') ?? ''
      const target = event.target instanceof Element ? event.target : null
      const typing = target?.closest('input, textarea, select, [contenteditable]')
      if (typing || document.querySelector('dialog[open]') || !looksLikeLink(text)) return
      event.preventDefault()
      onLink(text.trim())
    }
    document.addEventListener('paste', onPaste)
    return () => document.removeEventListener('paste', onPaste)
  }, [onLink])
}
