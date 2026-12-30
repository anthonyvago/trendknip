import { Button, ProgressBar } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { canCheck } from './appUpdate'
import { useAppUpdates } from './UpdatesProvider'

/** Check, download, and install an app update. Never installs during a running job. */
export function AppUpdate({ version }: { version: string }) {
  const { t } = useI18n()
  const { phase, check, download, install } = useAppUpdates()
  const errorKey = phase.name === 'error' ? `updates.error.${phase.code}` : ''

  return (
    <div className="grid gap-3">
      <p className="text-sm text-muted">{t('updates.installed', { version })}</p>
      <div aria-live="polite" className="grid gap-3 text-sm empty:hidden">
        {phase.name === 'current' && <p className="text-good">{t('updates.current')}</p>}
        {phase.name === 'error' && (
          <p className="text-bad">{t(hasMessage(errorKey) ? errorKey : 'updates.error.unknown')}</p>
        )}
        {(phase.name === 'available' || phase.name === 'downloaded') && (
          <div>
            <p className="font-semibold">
              {t(phase.name === 'available' ? 'updates.available' : 'customise.updates.ready', {
                version: phase.update.version,
              })}
            </p>
            {phase.update.notes && (
              <p className="mt-1 max-h-40 max-w-prose overflow-y-auto whitespace-pre-line text-muted">
                {phase.update.notes}
              </p>
            )}
          </div>
        )}
        {phase.name === 'downloaded' && phase.blocked && (
          <p className="text-bad">
            {t(phase.blocked === 'working' ? 'updates.busy' : 'customise.updates.unknownWork')}
          </p>
        )}
        {phase.name === 'downloading' && (
          <ProgressBar value={phase.progress} label={t('updates.downloading')} />
        )}
        {phase.name === 'installing' && <p>{t('updates.installing')}</p>}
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
          <Button onClick={() => void check()} disabled={!canCheck(phase)}>
            {phase.name === 'checking' ? t('updates.checking') : t('updates.check')}
          </Button>
        )}
      </div>
    </div>
  )
}

/** Next to "Settings" in the menu, once there is something to do. */
export function UpdateBadge() {
  const { t } = useI18n()
  const { phase } = useAppUpdates()
  if (phase.name !== 'available' && phase.name !== 'downloaded') return null
  return (
    <span className="ml-2 rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-on-accent">
      {t('customise.updates.badge')}
    </span>
  )
}
