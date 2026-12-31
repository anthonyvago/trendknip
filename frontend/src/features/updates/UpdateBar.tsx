import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'

import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { UpdateDialog } from './UpdateDialog'
import { UpdatedNote } from './UpdatedNote'
import { offered, progressOf, type Phase } from './updateFlow'
import { useAppUpdates } from './UpdatesProvider'

/** Text on the button in the corner. */
function useButtonText() {
  const { t, language } = useI18n()
  return (phase: Phase): string => {
    const version = offered(phase)?.version ?? ''
    switch (phase.name) {
      case 'downloading': {
        const percent = Math.floor((progressOf(phase) ?? 0) * 100)
        return t('updates.button.downloading', { percent: percent.toLocaleString(language) })
      }
      case 'downloaded':
        return phase.hold?.reason === 'working' && phase.hold.waiting
          ? t('updates.button.waiting')
          : t('updates.button.install', { version })
      case 'installing':
        return t('updates.button.installing')
      case 'error':
        return t(
          phase.during === 'check' ? 'updates.button.download' : `updates.button.${phase.during}_failed`,
          { version },
        )
      default:
        return t('updates.button.download', { version })
    }
  }
}

/**
 * The whole window, with a bar at the top as long as there is an update. A bar of its own,
 * because every screen already has buttons in the corner itself.
 */
export function UpdateFrame({ children }: { children: ReactNode }) {
  const { t } = useI18n()
  const { phase, isOpen, open } = useAppUpdates()
  const buttonText = useButtonText()
  const update = offered(phase)

  return (
    <div
      className="flex h-screen flex-col"
      style={{ '--update-bar': update ? '2.5rem' : '0rem' } as CSSProperties}
    >
      {update && (
        <div
          role="region"
          aria-label={t('updates.region')}
          className="flex h-10 flex-none items-center justify-end border-b border-line bg-surface px-3"
        >
          <Button variant="primary" className="btn-small px-3! tabular-nums" onClick={open}>
            {buttonText(phase)}
          </Button>
        </div>
      )}
      <div className="min-h-0 flex-1">{children}</div>
      {isOpen && update ? <UpdateDialog /> : <Announcement />}
      <UpdatedNote />
    </div>
  )
}

/** Tells a screen reader the big steps. Every percent would never stop talking. */
export function Announcement() {
  const { t } = useI18n()
  const { phase } = useAppUpdates()
  const quarter = Math.floor((progressOf(phase) ?? 0) * 4) * 25
  const text =
    phase.name === 'available'
      ? t('updates.available', { version: phase.update.version })
      : phase.name === 'downloading' && quarter > 0 && quarter < 100
        ? t('updates.button.downloading', { percent: quarter })
        : phase.name === 'downloaded'
          ? t('updates.ready', { version: phase.update.version })
          : ''
  // Only a change of the text is read out, so it has to come after the element.
  const [shown, setShown] = useState('')
  useEffect(() => setShown(text), [text])
  return (
    <p role="status" className="sr-only">
      {shown}
    </p>
  )
}
