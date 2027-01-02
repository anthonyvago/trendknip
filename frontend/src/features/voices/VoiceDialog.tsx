import { useEffect, type ReactNode, type SyntheticEvent } from 'react'
import { createPortal } from 'react-dom'

import { Dialog } from '../../components/ui'
import { stopVoice } from './player'

const stay = (event: SyntheticEvent) => event.stopPropagation()

/** Outside the form that it can be opened from, so Enter in a field here sends nothing there. */
export function VoiceDialog(props: {
  title: string
  footer: ReactNode
  onClose: () => void
  children: ReactNode
}) {
  useEffect(() => stopVoice, [])
  return createPortal(
    <div onSubmit={stay} onKeyDown={stay} onPaste={stay}>
      <Dialog wide {...props} />
    </div>,
    document.body,
  )
}
