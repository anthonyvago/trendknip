import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { openExternal } from '../../api/bridge'
import { ApiError } from '../../api/client'
import {
  getPublication,
  isBusy,
  useDeletePublication,
  useRefreshStatus,
  useRetryPublication,
  type Problem,
  type Publication,
} from '../../api/publish'
import { Button, Dialog, ProgressBar } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { addDays, dayKey, formatMoment } from './dates'
import { platformName } from './draft'
import { PublishError, usePublishErrorText } from './parts'
import { useProblemText } from './problems'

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
  if (publication.status === 'failed')
    return (
      <div className="grid gap-2">
        {isUnknown(publication) ? (
          <>
            <p>{t('publish.unknown.text', { channel: publication.channel_name })}</p>
            <p>{t('publish.unknown.choice', { channel: publication.channel_name })}</p>
          </>
        ) : (
          <p>{errorText(publication.error_code)}</p>
        )}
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

const codeOf = (error: unknown) => (error instanceof ApiError ? error.code : '')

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
  const code = codeOf(remove.error)
  const isOnline = publication.status === 'published' || code === 'already_published'
  // Postiz could not be asked. Leaving the post there is then the user's decision.
  const offerLocal = remove.isError && code !== 'busy' && !isOnline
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
              remove.mutate(
                { id: publication.id, localOnly: isOnline || offerLocal },
                { onSuccess: onDeleted },
              )
            }
          >
            {t(isOnline || offerLocal ? 'publish.delete.local' : 'publish.post.delete')}
          </Button>
        </>
      }
    >
      <PublishError error={remove.error} />
      <p>
        {t(offerLocal ? 'publish.delete.local.help' : deleteText(publication), {
          channel: publication.channel_name,
        })}
      </p>
    </Dialog>
  )
}

/** What the user has to agree to, one risk at a time. The keys are error codes. */
const RISKS: Record<string, { title: MessageKey; text: MessageKey; action: MessageKey }> = {
  unknown_outcome: {
    title: 'publish.risk.unknown.title',
    text: 'publish.risk.unknown.text',
    action: 'publish.risk.unknown.action',
  },
  remote_missing: {
    title: 'publish.risk.missing.title',
    text: 'publish.risk.missing.text',
    action: 'publish.risk.missing.action',
  },
  date_in_past: {
    title: 'publish.confirm.title',
    text: 'publish.risk.late.text',
    action: 'publish.confirm.action.one',
  },
  not_confirmed: {
    title: 'publish.confirm.title',
    text: 'publish.risk.now.text',
    action: 'publish.confirm.action.one',
  },
}

/** Another post of this clip on this channel is in the way. */
function ShowOther({ id }: { id: string }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const show = async () => {
    const other = await getPublication(id)
    await navigate(`/publish?view=calendar&day=${dayKey(momentOf(other))}`)
  }
  return (
    <Button onClick={() => void show().catch(() => undefined)}>
      {t('publish.post.show_other')}
    </Button>
  )
}

/** Tries again. The backend names every risk, and each needs its own answer. */
function RetryButton({ publication, label }: { publication: Publication; label: MessageKey }) {
  const { t } = useI18n()
  const problemText = useProblemText()
  const retry = useRetryPublication()
  const code = codeOf(retry.error)
  const risk = RISKS[code]
  const accepted = retry.variables?.accept ?? []
  const details = retry.error instanceof ApiError ? retry.error.data : {}
  return (
    <>
      <Button
        disabled={retry.isPending}
        onClick={() => retry.mutate({ id: publication.id, accept: [] })}
      >
        {t(label)}
      </Button>
      {risk ? (
        <Dialog
          // A new risk is a new question, with the focus on the safe answer again.
          key={code}
          title={t(risk.title)}
          onClose={retry.reset}
          footer={
            <>
              <Button onClick={retry.reset}>{t('publish.back')}</Button>
              <Button
                variant="danger"
                onClick={() =>
                  retry.mutate({ id: publication.id, accept: [...accepted, code] })
                }
              >
                {t(risk.action)}
              </Button>
            </>
          }
        >
          <p>{t(risk.text, { channel: publication.channel_name })}</p>
        </Dialog>
      ) : (
        <PublishError error={retry.error}>
          {typeof details.publication_id === 'string' && (
            <ShowOther id={details.publication_id} />
          )}
          {code === 'validation_failed' && (
            <>
              <ul className="grid basis-full list-disc gap-1 pl-4">
                {(details.problems as Problem[]).map((problem) => (
                  <li key={problem.field + problem.code}>
                    {problemText(problem, publication.channel_name)}
                  </li>
                ))}
              </ul>
              <Link to={`/publish?clips=${publication.clip_id}`} className="btn btn-secondary">
                {t('publish.post.prepare_again')}
              </Link>
            </>
          )}
        </PublishError>
      )}
    </>
  )
}

/** Only the user can see whether the post is there. */
function UnknownOutcome({
  publication,
  onDeleted,
}: {
  publication: Publication
  onDeleted: () => void
}) {
  const { t } = useI18n()
  const refresh = useRefreshStatus()
  const remove = useDeletePublication()
  const from = addDays(momentOf(publication), 0)
  const period = { from: from.toISOString(), to: addDays(from, 1).toISOString() }

  /** Following the post is better than forgetting it, so first try to take it over. */
  const isThere = async () => {
    const current = await refresh.mutateAsync(period)
    const found = current.find(({ id }) => id === publication.id)
    if (found && isUnknown(found))
      remove.mutate({ id: publication.id, localOnly: true }, { onSuccess: onDeleted })
  }

  return (
    <>
      <PublishError error={remove.error ?? refresh.error} />
      {refresh.isSuccess && <p role="status">{t('publish.unknown.still')}</p>}
      <div className="flex flex-wrap gap-2">
        <Button disabled={refresh.isPending} onClick={() => refresh.mutate(period)}>
          {t(refresh.isPending ? 'publish.calendar.refreshing' : 'publish.unknown.check')}
        </Button>
        <Button
          disabled={refresh.isPending || remove.isPending}
          onClick={() => void isThere().catch(() => undefined)}
        >
          {t('publish.unknown.there')}
        </Button>
        <RetryButton publication={publication} label="publish.unknown.missing" />
      </div>
    </>
  )
}

function Retry({ publication }: { publication: Publication }) {
  const { t, language } = useI18n()
  return (
    <div className="grid justify-items-start gap-2">
      <p className="text-xs text-muted">
        {t('publish.post.retry.help')}{' '}
        {publication.retry_at &&
          t('publish.post.retry.from', {
            moment: formatMoment(new Date(publication.retry_at), language),
          })}
      </p>
      <RetryButton publication={publication} label="publish.retry" />
    </div>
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
  const { channel_name: channel, remote_url: url } = publication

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
      {publication.status === 'failed' && !isUnknown(publication) && (
        <Retry publication={publication} />
      )}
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
