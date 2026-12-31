import { Link } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useQuota, useSync, type FeedStatus } from '../../api/discover'
import { Button, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { formatMoment } from './format'

export const KEY_SETTINGS = '/settings/discover'
const KEY_PROBLEMS = ['key_missing', 'key_invalid', 'api_not_enabled']

/** When the feed was last updated, and the button to do it now. */
export function SyncStatus({
  status,
  sync,
}: {
  status: FeedStatus | undefined
  sync: ReturnType<typeof useSync>
}) {
  const { t, language } = useI18n()
  const syncing = status?.syncing || sync.isPending
  return (
    <>
      <p role="status" className="text-sm text-muted tabular-nums">
        {syncing
          ? t('discover.syncing')
          : status?.last_synced_at
            ? t('discover.synced', { time: formatMoment(status.last_synced_at, language) })
            : ''}
      </p>
      <Button busy={syncing} disabled={!status?.has_key} onClick={() => sync.mutate()}>
        {t('discover.sync')}
      </Button>
    </>
  )
}

/** The code of whatever keeps the feed from updating, if anything does. */
export function syncProblem(
  status: FeedStatus | undefined,
  sync: ReturnType<typeof useSync>,
): string | null {
  if (!status) return null
  if (!status.has_key) return 'key_missing'
  if (status.syncing) return null
  const updatedSince = Date.parse(status.last_synced_at ?? '') > sync.submittedAt
  return sync.error instanceof ApiError && !updatedSince ? sync.error.code : status.last_error
}

/** Says why the list is not up to date and what to do about it. */
export function SyncProblem({ code, status }: { code: string; status: FeedStatus }) {
  const { t, language } = useI18n()
  const errorText = useErrorText()
  const quota = useQuota().data
  const synced = status.last_synced_at
  const when = (iso: string) => formatMoment(iso, language)

  let text = errorText(code)
  if (code === 'quota_exceeded' && quota) {
    text = t('discover.problem.quota', { time: when(quota.resets_at) })
  } else if (code === 'offline' && synced) {
    text = t('discover.problem.offline', { time: when(synced) })
  }
  return (
    <p role="status">
      {text}{' '}
      {KEY_PROBLEMS.includes(code) && (
        <Link to={KEY_SETTINGS} className="font-medium text-text underline">
          {t('discover.key_settings')}
        </Link>
      )}
    </p>
  )
}
