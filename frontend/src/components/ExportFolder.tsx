import type { ReactNode } from 'react'

import { reveal } from '../api/bridge'
import { useExportFolder } from '../api/clips'
import { useSettings, useUpdateSettings } from '../api/settings'
import { useI18n } from '../i18n'
import { Button, ErrorNote } from './ui'

/** Where finished clips go, in full, with a button to open it. */
export function ExportFolder({ label, children }: { label?: string; children?: ReactNode }) {
  const { t } = useI18n()
  const settings = useSettings()
  const update = useUpdateSettings()
  const open = useExportFolder()
  if (!settings.data) return null
  const { path, suggested } = settings.data.export_folder
  const answer = (default_folder: 'videos' | 'app') =>
    update.mutate({ export: { default_folder } })

  return (
    <div className="grid gap-3 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <p className="min-w-0 flex-1 basis-60 break-words">
          {label && <span className="text-muted">{label} </span>}
          <span className="break-all">{path}</span>
        </p>
        <Button
          busy={open.isPending}
          onClick={() => open.mutate(undefined, { onSuccess: ({ show }) => void reveal(show) })}
        >
          {t('export.folder.open')}
        </Button>
        {children}
      </div>
      {suggested && (
        <section
          aria-label={t('export.folder.offer')}
          className="grid gap-3 rounded-tk border border-line bg-surface px-4 py-3"
        >
          <p>{t('export.folder.offer.text', { path: suggested })}</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" busy={update.isPending} onClick={() => answer('videos')}>
              {t('export.folder.offer.yes')}
            </Button>
            <Button variant="quiet" disabled={update.isPending} onClick={() => answer('app')}>
              {t('export.folder.offer.no')}
            </Button>
          </div>
        </section>
      )}
      <ErrorNote error={open.error ?? update.error} />
    </div>
  )
}
