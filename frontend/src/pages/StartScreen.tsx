import { restartBackend, type BackendStatus } from '../api/bridge'
import { Button, ProgressBar } from '../components/ui'
import { hasMessage, useI18n } from '../i18n'

/** Shown until the backend answers. The window itself is there right away. */
export function StartScreen({ status }: { status: BackendStatus }) {
  const { t } = useI18n()
  const reasonKey = status.state === 'failed' ? `start.failed.${status.reason}` : ''

  return (
    <main className="grid min-h-screen place-content-center gap-5 p-8 text-center">
      <h1 className="font-display text-3xl font-bold">{t('app.name')}</h1>
      {status.state === 'failed' ? (
        <div role="alert" className="grid max-w-md justify-items-center gap-4">
          <p>{t(hasMessage(reasonKey) ? reasonKey : 'start.failed')}</p>
          {!hasMessage(reasonKey) && (
            <p className="text-sm break-words text-muted">{status.reason}</p>
          )}
          {status.backup && (
            <p className="text-sm break-words text-muted select-text">
              {t('start.backup', { file: status.backup })}
            </p>
          )}
          {status.reason !== 'newer_data' && (
            <Button variant="primary" onClick={() => void restartBackend()}>
              {t('start.retry')}
            </Button>
          )}
        </div>
      ) : (
        <div className="grid w-72 gap-3">
          <ProgressBar value={null} label={t('start.loading')} />
          <p className="text-sm text-muted">{t('start.loading')}</p>
        </div>
      )}
    </main>
  )
}
