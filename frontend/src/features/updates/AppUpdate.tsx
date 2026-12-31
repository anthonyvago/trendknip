import { useState } from 'react'

import {
  checkForUpdate,
  downloadUpdate,
  installUpdate,
  type AvailableUpdate,
  type UpdateChannel,
} from '../../api/bridge'
import { getHealth } from '../../api/system'
import { Button, ProgressBar } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'

type Phase =
  | { name: 'idle' }
  | { name: 'checking' }
  | { name: 'current' }
  | { name: 'available'; update: AvailableUpdate }
  | { name: 'downloading'; update: AvailableUpdate; progress: number | null }
  | { name: 'downloaded'; update: AvailableUpdate }
  | { name: 'installing' }
  | { name: 'error'; code: string }

/** Check, download, and install an app update. Never installs during a running job. */
export function AppUpdate({ version, channel }: { version: string; channel: UpdateChannel }) {
  const { t } = useI18n()
  const [phase, setPhase] = useState<Phase>({ name: 'idle' })
  const [busy, setBusy] = useState(false)

  const fail = (error: unknown) => setPhase({ name: 'error', code: String(error) })

  const check = async () => {
    setPhase({ name: 'checking' })
    try {
      const update = await checkForUpdate(channel)
      setPhase(update ? { name: 'available', update } : { name: 'current' })
    } catch (error) {
      fail(error)
    }
  }

  const download = async (update: AvailableUpdate) => {
    setPhase({ name: 'downloading', update, progress: null })
    try {
      await downloadUpdate(({ received, total }) =>
        setPhase({ name: 'downloading', update, progress: total ? received / total : null }),
      )
      setPhase({ name: 'downloaded', update })
    } catch (error) {
      fail(error)
    }
  }

  const install = async () => {
    const health = await getHealth().catch(() => null)
    if (health && (health.running_job || health.queued > 0)) {
      setBusy(true)
      return
    }
    setPhase({ name: 'installing' })
    await installUpdate().catch(fail)
  }

  const errorKey = phase.name === 'error' ? `updates.error.${phase.code}` : ''

  return (
    <div className="grid gap-3">
      <p className="text-sm text-muted">{t('updates.installed', { version })}</p>
      <div aria-live="polite" className="grid gap-3">
        {phase.name === 'current' && <p className="text-good">{t('updates.current')}</p>}
        {phase.name === 'error' && (
          <p className="text-bad">{t(hasMessage(errorKey) ? errorKey : 'updates.error.unknown')}</p>
        )}
        {(phase.name === 'available' || phase.name === 'downloaded') && (
          <div>
            <p className="font-semibold">{t('updates.available', { version: phase.update.version })}</p>
            {phase.update.notes && (
              <p className="mt-1 whitespace-pre-line text-sm text-muted">{phase.update.notes}</p>
            )}
          </div>
        )}
        {phase.name === 'downloading' && (
          <ProgressBar value={phase.progress} label={t('updates.downloading')} />
        )}
        {phase.name === 'installing' && <p>{t('updates.installing')}</p>}
        {busy && <p className="text-bad">{t('updates.busy')}</p>}
      </div>
      <div>
        {phase.name === 'available' ? (
          <Button variant="primary" onClick={() => void download(phase.update)}>
            {t('updates.download')}
          </Button>
        ) : phase.name === 'downloaded' ? (
          <Button variant="primary" onClick={() => void install()}>
            {t('updates.install')}
          </Button>
        ) : (
          <Button
            onClick={() => void check()}
            disabled={['checking', 'downloading', 'installing'].includes(phase.name)}
          >
            {phase.name === 'checking' ? t('updates.checking') : t('updates.check')}
          </Button>
        )}
      </div>
    </div>
  )
}
