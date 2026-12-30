import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import notices from '../../../../../THIRD_PARTY_NOTICES.md?raw'
import { pickSavePath, reveal } from '../../../api/bridge'
import { getHealth, getSystem } from '../../../api/system'
import { Button, Dialog, ErrorNote } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Group } from '../fields'
import { PrivacySummary } from '../PrivacySummary'
import { saveReport } from '../requests'

function Check({ ok, label, detail }: { ok: boolean; label: string; detail: string }) {
  const { t } = useI18n()
  return (
    <li className="flex items-baseline gap-3 py-2 text-sm">
      <span className={`w-16 shrink-0 font-semibold ${ok ? 'text-good' : 'text-bad'}`}>
        {t(ok ? 'settings.about.ok' : 'settings.about.missing')}
      </span>
      <span className="font-medium">{label}</span>
      <span className="ml-auto truncate text-muted">{detail}</span>
    </li>
  )
}

export function About() {
  const { t } = useI18n()
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth })
  const system = useQuery({ queryKey: ['system'], queryFn: getSystem, staleTime: Infinity })
  const [licences, setLicences] = useState(false)
  const report = system.data

  return (
    <>
      <Group title={t('settings.about.version', { version: health.data?.version ?? '…' })}>
        {report ? (
          <ul className="divide-y divide-line">
            <Check ok label={t('settings.about.engine')} detail={`Python ${report.python_version}`} />
            <Check
              ok={report.ffmpeg_version !== null}
              label={t('settings.about.video')}
              detail={`FFmpeg ${report.ffmpeg_version ?? ''}`}
            />
            <Check ok={report.has_libass} label={t('settings.about.captions')} detail="libass" />
            <Check
              ok={report.ready}
              label={t('settings.about.analysis')}
              detail={report.gpu_name ?? t('settings.about.cpu')}
            />
          </ul>
        ) : (
          <p className="text-sm text-muted">
            {t(system.isError ? 'settings.about.failed' : 'settings.about.checking')}
          </p>
        )}
      </Group>
      <Group title={t('settings.about.report')} intro={t('settings.about.report.intro')}>
        <ReportButton />
      </Group>
      <Group title={t('settings.about.privacy')}>
        <PrivacySummary />
      </Group>
      <Group title={t('settings.about.licences')} intro={t('settings.about.licences.intro')}>
        <div>
          <Button onClick={() => setLicences(true)}>{t('settings.about.licences.show')}</Button>
        </div>
      </Group>
      {licences && (
        <Dialog
          title={t('settings.about.licences')}
          onClose={() => setLicences(false)}
          footer={<Button onClick={() => setLicences(false)}>{t('settings.close')}</Button>}
        >
          <pre
            tabIndex={0}
            className="max-h-[55vh] overflow-auto font-sans text-xs whitespace-pre-wrap text-muted"
          >
            {notices}
          </pre>
        </Dialog>
      )}
    </>
  )
}

function ReportButton() {
  const { t } = useI18n()
  const report = useMutation({
    mutationFn: async () => {
      const path = await pickSavePath(t('settings.about.report.filename'), [
        { name: t('settings.about.report.filetype'), extensions: ['txt'] },
      ])
      if (path) await saveReport(path)
      return path
    },
  })
  const path = report.data

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={report.isPending} onClick={() => report.mutate()}>
          {t('settings.about.report.make')}
        </Button>
        {path && (
          <Button variant="quiet" onClick={() => void reveal(path)}>
            {t('settings.about.report.show')}
          </Button>
        )}
        <p role="status" className="text-sm text-good">
          {path && t('settings.about.report.done')}
        </p>
      </div>
      <ErrorNote error={report.error} />
    </div>
  )
}
