import { useQuery } from '@tanstack/react-query'

import { getHealth, getSystem } from '../api/system'
import { Card } from '../components/ui'
import { AppUpdate } from '../features/updates/AppUpdate'
import { useI18n } from '../i18n'

function Check({ ok, label, detail }: { ok: boolean; label: string; detail: string }) {
  const { t } = useI18n()
  return (
    <li className="flex items-baseline gap-3 py-2">
      <span className={`w-16 shrink-0 text-sm font-semibold ${ok ? 'text-good' : 'text-bad'}`}>
        {t(ok ? 'status.ok' : 'status.missing')}
      </span>
      <span className="font-medium">{label}</span>
      <span className="ml-auto truncate text-sm text-muted">{detail}</span>
    </li>
  )
}

export function StatusScreen() {
  const { t } = useI18n()
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth })
  const system = useQuery({ queryKey: ['system'], queryFn: getSystem, staleTime: Infinity })
  const report = system.data

  return (
    <main className="mx-auto grid max-w-2xl gap-6 p-10">
      <header>
        <h1 className="font-display text-3xl font-bold">{t('app.name')}</h1>
        <p className="mt-1 text-muted">{t('status.intro')}</p>
      </header>
      <Card>
        <h2 className="font-display text-lg font-semibold">{t('status.title')}</h2>
        {report ? (
          <ul className="mt-2 divide-y divide-line">
            <Check ok label={t('status.engine')} detail={`Python ${report.python_version}`} />
            <Check
              ok={report.ffmpeg_version !== null}
              label={t('status.ffmpeg')}
              detail={report.ffmpeg_version ?? ''}
            />
            <Check ok={report.has_libass} label={t('status.captions')} detail="libass" />
            <Check
              ok={report.ready}
              label={t('status.analysis')}
              detail={report.gpu_name ?? t('status.cpu')}
            />
          </ul>
        ) : (
          <p className="mt-3 text-muted">{t(system.isError ? 'status.error' : 'status.checking')}</p>
        )}
      </Card>
      <Card>
        <h2 className="mb-2 font-display text-lg font-semibold">{t('updates.title')}</h2>
        <AppUpdate version={health.data?.version ?? '…'} channel="stable" />
      </Card>
    </main>
  )
}
