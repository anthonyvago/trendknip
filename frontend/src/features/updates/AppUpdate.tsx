import { useVersion } from '../../api/system'
import { Button } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { canCheck, offered } from './updateFlow'
import { useAppUpdates } from './UpdatesProvider'

/** The version of the app, and looking for a newer one. The rest is in the pop-up. */
export function AppUpdate() {
  const { t } = useI18n()
  const { phase, check } = useAppUpdates()
  const version = useVersion() ?? '…'
  const errorKey = phase.name === 'error' ? `updates.error.${phase.code}` : ''
  const update = phase.name === 'checking' ? null : offered(phase)

  return (
    <div className="grid gap-3">
      <p className="text-sm text-muted">{t('updates.installed', { version })}</p>
      <div aria-live="polite" className="grid gap-3 text-sm empty:hidden">
        {phase.name === 'current' && (
          <p className="text-good">{t('updates.newest', { version })}</p>
        )}
        {phase.name === 'error' && phase.during === 'check' && (
          <p className="text-bad">
            {t(hasMessage(errorKey) ? errorKey : 'updates.error.check_failed')}
          </p>
        )}
        {update && (
          <p>
            <span className="font-semibold">
              {t('updates.available', { version: update.version })}
            </span>
            <br />
            {t('updates.available.help')}
          </p>
        )}
      </div>
      {!update && (
        <div>
          <Button onClick={() => void check()} busy={!canCheck(phase)}>
            {phase.name === 'checking' ? t('updates.checking') : t('updates.look')}
          </Button>
        </div>
      )}
    </div>
  )
}
