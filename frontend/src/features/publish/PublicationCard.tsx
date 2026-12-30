import { useState } from 'react'

import { openExternal } from '../../api/bridge'
import { ApiError } from '../../api/client'
import {
  isBusy,
  useDeletePublication,
  useRefreshStatus,
  useRetryPublication,
  type Publication,
} from '../../api/publish'
import { Button, Dialog, ProgressBar } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { addDays, formatMoment } from './dates'
import { platformName } from './draft'
import { PublishError, usePublishErrorText } from './parts'

const isUnknown = ({ status, error_code: code }: Publication) =>
  status === 'failed' && code === 'unknown_outcome'

/** Sent to go online right away, but Postiz has not confirmed that it did. */
const isOnItsWay = ({ mode, status }: Publication) => mode === 'now' && status === 'scheduled'

export function statusKey(publication: Publication): MessageKey {
  if (isUnknown(publication)) return 'publish.status.unknown_outcome'
  if (isOnItsWay(publication)) return 'publish.status.sent'
  return `publish.status.${publication.status}`
}

/** When it goes or went online, else when it was made. */
export const momentOf = ({ scheduled_at, created_at }: Publication) =>
  new Date(scheduled_at ?? created_at)

function statusColor(publication: Publication) {
  if (publication.status === 'failed') return 'border-bad text-bad'
  if (publication.status === 'published') return 'border-good text-good'
  return 'border-line text-text'
}

function Explanation({ publication }: { publication: Publication }) {
  const { t, language } = useI18n()
  const errorText = usePublishErrorText()
  const moment = formatMoment(momentOf(publication), language)
  if (isBusy(publication))
    return (
      <ProgressBar
        value={publication.progress}
        label={t('publish.post.progress', { channel: publication.channel_name })}
      />
    )
  if (isUnknown(publication))
    return (
      <div className="grid gap-2">
        <p>{t('publish.unknown.text', { channel: publication.channel_name })}</p>
        <p>{t('publish.unknown.choice', { channel: publication.channel_name })}</p>
      </div>
    )
  if (publication.status === 'failed')
    return (
      <div className="grid gap-2">
        <p>{errorText(publication.error_code)}</p>
        {publication.error && (
          <details>
            <summary className="cursor-pointer text-xs text-muted">
              {t('publish.post.details')}
            </summary>
            <p className="mt-1 text-xs break-words">{publication.error}</p>
          </details>
        )}
      </div>
    )
  if (isOnItsWay(publication)) return <p>{t('publish.post.sent')}</p>
  if (publication.status === 'draft') return <p>{t('publish.post.draft')}</p>
  return (
    <p>
      {t(
        publication.status === 'published' ? 'publish.post.published' : 'publish.post.scheduled',
        { moment },
      )}
    </p>
  )
}

function deleteText(publication: Publication): MessageKey {
  if (isOnItsWay(publication)) return 'publish.delete.sent'
  if (publication.status === 'published') return 'publish.delete.published'
  return publication.status === 'failed' ? 'publish.delete.failed' : 'publish.delete.waiting'
}

function DeleteDialog({
  publication,
  onClose,
  onDeleted,
}: {
  publication: Publication
  onClose: () => void
  onDeleted: () => void
}) {
  const { t } = useI18n()
  const remove = useDeletePublication()
  // Postiz could not be asked. Leaving the post there is then the user's decision.
  const localOnly =
    remove.isError && !(remove.error instanceof ApiError && remove.error.code === 'busy')
  return (
    <Dialog
      title={t('publish.delete.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('publish.back')}</Button>
          <Button
            variant="danger"
            disabled={remove.isPending}
            onClick={() =>
              remove.mutate({ id: publication.id, localOnly }, { onSuccess: onDeleted })
            }
          >
            {t(localOnly ? 'publish.delete.local' : 'publish.post.delete')}
          </Button>
        </>
      }
    >
      <p>{t(deleteText(publication), { channel: publication.channel_name })}</p>
      <PublishError error={remove.error} />
      {localOnly && <p>{t('publish.delete.local.help')}</p>}
    </Dialog>
  )
}

/** The user decides, because only they can see whether the post is there. */
function UnknownOutcome({
  publication,
  onDeleted,
}: {
  publication: Publication
  onDeleted: () => void
}) {
  const { t } = useI18n()
  const [confirming, setConfirming] = useState(false)
  const refresh = useRefreshStatus()
  const retry = useRetryPublication()
  const remove = useDeletePublication()
  const moment = momentOf(publication)
  return (
    <>
      <PublishError error={retry.error ?? remove.error ?? refresh.error} />
      <div className="flex flex-wrap gap-2">
        <Button
          disabled={refresh.isPending}
          onClick={() =>
            refresh.mutate({
              from: addDays(moment, 0).toISOString(),
              to: addDays(moment, 1).toISOString(),
            })
          }
        >
          {t(refresh.isPending ? 'publish.calendar.refreshing' : 'publish.unknown.check')}
        </Button>
        <Button
          disabled={remove.isPending}
          onClick={() =>
            remove.mutate({ id: publication.id, localOnly: true }, { onSuccess: onDeleted })
          }
        >
          {t('publish.unknown.there')}
        </Button>
        <Button disabled={retry.isPending} onClick={() => setConfirming(true)}>
          {t('publish.unknown.missing')}
        </Button>
      </div>
      {confirming && (
        <Dialog
          title={t('publish.unknown.confirm.title')}
          onClose={() => setConfirming(false)}
          footer={
            <>
              <Button onClick={() => setConfirming(false)}>{t('publish.back')}</Button>
              <Button
                variant="danger"
                onClick={() => {
                  setConfirming(false)
                  retry.mutate({ id: publication.id, confirmed: true })
                }}
              >
                {t('publish.unknown.confirm.action')}
              </Button>
            </>
          }
        >
          <p>{t('publish.unknown.confirm.text', { channel: publication.channel_name })}</p>
        </Dialog>
      )}
    </>
  )
}

function Retry({ publication }: { publication: Publication }) {
  const { t, language } = useI18n()
  const retry = useRetryPublication()
  return (
    <>
      <PublishError error={retry.error} />
      <div className="grid justify-items-start gap-2">
        <p className="text-xs text-muted">
          {t('publish.post.retry.help')}{' '}
          {publication.retry_at &&
            t('publish.post.retry.from', {
              moment: formatMoment(new Date(publication.retry_at), language),
            })}
        </p>
        <Button
          disabled={retry.isPending}
          onClick={() => retry.mutate({ id: publication.id, confirmed: false })}
        >
          {t('publish.retry')}
        </Button>
      </div>
    </>
  )
}

/** Only web addresses are opened, whatever the server answered. */
const isWebAddress = (url: string) => /^https?:\/\//i.test(url)

function PostLink({ url }: { url: string }) {
  const { t } = useI18n()
  const [failed, setFailed] = useState(false)
  return (
    <>
      <Button onClick={() => void openExternal(url).catch(() => setFailed(true))}>
        {t('publish.post.open')}
      </Button>
      {failed && (
        <p role="alert" className="basis-full text-xs break-all select-text">
          {t('publish.post.open.failed', { url })}
        </p>
      )}
    </>
  )
}

/** One post on one channel: what happened to it, and what the user can do now. */
export function PublicationCard({
  publication,
  onDeleted,
}: {
  publication: Publication
  onDeleted: () => void
}) {
  const { t } = useI18n()
  const [deleting, setDeleting] = useState(false)
  const { status, error_code: code, channel_name: channel, remote_url: url } = publication
  // Trying again with a moment in the past cannot work.
  const canRetry = status === 'failed' && !isUnknown(publication) && code !== 'date_in_past'

  return (
    <article
      aria-label={`${publication.clip_title}, ${channel}`}
      className="grid grid-cols-1 gap-3 rounded-tk border border-line bg-surface p-4 text-sm"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="line-clamp-2 font-semibold">{publication.clip_title}</h3>
          <p className="break-words text-muted">
            {channel} · {platformName(publication.provider)}
          </p>
        </div>
        <span
          role="status"
          className={`shrink-0 rounded-full border px-2 py-0.5 text-xs font-medium ${statusColor(publication)}`}
        >
          {t(statusKey(publication))}
        </span>
      </div>
      <Explanation publication={publication} />
      {isUnknown(publication) && <UnknownOutcome publication={publication} onDeleted={onDeleted} />}
      {canRetry && <Retry publication={publication} />}
      {!isBusy(publication) && (
        <div className="flex flex-wrap items-center gap-2">
          {url && isWebAddress(url) && <PostLink url={url} />}
          {!isUnknown(publication) && (
            <Button
              variant="quiet"
              className="-ml-3.5"
              aria-label={t('publish.post.delete.label', { channel })}
              onClick={() => setDeleting(true)}
            >
              {t('publish.post.delete')}
            </Button>
          )}
        </div>
      )}
      {deleting && (
        <DeleteDialog
          publication={publication}
          onClose={() => setDeleting(false)}
          onDeleted={() => {
            setDeleting(false)
            onDeleted()
          }}
        />
      )}
    </article>
  )
}
