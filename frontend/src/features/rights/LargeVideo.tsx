import type { ImportEstimate } from '../../api/rights'
import { formatBytes, formatDuration } from '../../app/format'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'

/** Asks before a download that takes long or a lot of space. */
export function LargeVideo({
  estimate,
  busy,
  error,
  onConfirm,
  onCancel,
}: {
  estimate: ImportEstimate
  busy: boolean
  error: unknown
  onConfirm: () => void
  onCancel: () => void
}) {
  const { t, language } = useI18n()
  return (
    <Dialog
      title={t('rights.large')}
      onClose={onCancel}
      footer={
        <>
          <Button onClick={onCancel}>{t('rights.large.cancel')}</Button>
          <Button variant="primary" disabled={busy} onClick={onConfirm}>
            {t('rights.large.confirm')}
          </Button>
        </>
      }
    >
      <p>
        {t('rights.large.text', {
          duration: formatDuration(estimate.duration_s),
          size: formatBytes(estimate.estimated_bytes, language),
          free: formatBytes(estimate.free_bytes, language),
        })}
      </p>
      <ErrorNote error={error} />
    </Dialog>
  )
}
