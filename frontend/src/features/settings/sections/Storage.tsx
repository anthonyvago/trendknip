import { reveal } from '../../../api/bridge'
import { useStorage } from '../../../api/storage'
import { formatBytes } from '../../../app/format'
import { Button, ErrorNote } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Group } from '../fields'

const PARTS = ['media', 'work', 'exports', 'models'] as const

export function Storage() {
  const { t, language } = useI18n()
  const storage = useStorage()
  const data = storage.data

  if (!data) {
    return storage.error ? (
      <ErrorNote error={storage.error}>
        <Button onClick={() => void storage.refetch()}>{t('settings.retry')}</Button>
      </ErrorNote>
    ) : (
      <p className="text-sm text-muted">{t('settings.storage.loading')}</p>
    )
  }

  const total = PARTS.reduce((sum, part) => sum + data[`${part}_bytes`], 0)
  return (
    <>
      <Group
        title={t('settings.storage.used', { size: formatBytes(total, language) })}
        intro={t('settings.storage.free', { size: formatBytes(data.free_bytes, language) })}
      >
        <dl className="grid gap-4">
          {PARTS.map((part) => {
            const bytes = data[`${part}_bytes`]
            return (
              <div key={part} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1.5 text-sm">
                <dt>
                  <span className="font-medium">{t(`settings.storage.${part}`)}</span>
                  <span className="block text-xs text-muted">
                    {t(`settings.storage.${part}.help`)}
                  </span>
                </dt>
                <dd className="tabular-nums">{formatBytes(bytes, language)}</dd>
                <dd aria-hidden="true" className="col-span-2 h-1.5 rounded-full bg-line">
                  <span
                    className="block h-full rounded-full bg-accent"
                    style={{ width: `${total ? (bytes / total) * 100 : 0}%` }}
                  />
                </dd>
              </div>
            )
          })}
        </dl>
      </Group>
      <Group title={t('settings.storage.folder')} intro={t('settings.storage.folder.intro')}>
        <div className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 flex-1 basis-60 text-sm break-words">{data.root}</p>
          <Button onClick={() => void reveal(data.root)}>{t('settings.storage.open')}</Button>
        </div>
      </Group>
    </>
  )
}
