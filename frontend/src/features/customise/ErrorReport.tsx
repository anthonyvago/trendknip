import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'

import { pickSavePath, reveal } from '../../api/bridge'
import { saveReport } from '../../api/customise'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'

/** Saves a file the user reads first and sends by hand (SPECIFICATION.md, 13.3). */
export function ErrorReport() {
  const { t } = useI18n()
  const [saved, setSaved] = useState<string | null>(null)
  const save = useMutation({ mutationFn: saveReport })

  const create = async () => {
    const path = await pickSavePath('trendknip-report.txt', [
      { name: t('customise.report.fileType'), extensions: ['txt'] },
    ])
    if (!path) return
    setSaved(null)
    save.mutate(path, { onSuccess: () => setSaved(path) })
  }

  return (
    <div className="grid justify-items-start gap-3">
      <p className="max-w-prose text-sm text-muted">{t('customise.report.text')}</p>
      <Button disabled={save.isPending} onClick={() => void create()}>
        {t('customise.report.create')}
      </Button>
      <ErrorNote error={save.error} />
      <div role="status" className="flex flex-wrap items-center gap-3 text-sm empty:hidden">
        {saved && (
          <>
            <p className="text-good">{t('customise.report.done')}</p>
            <Button variant="quiet" onClick={() => void reveal(saved)}>
              {t('customise.report.show')}
            </Button>
          </>
        )}
      </div>
    </div>
  )
}
