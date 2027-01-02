import { useEffect, useRef, useState, type FocusEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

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
import { audienceKey, platformName } from './draft'
import { PublishError, usePublishErrorText } from './parts'
import { ExternalLink, OpenPostiz } from './postiz'
import { useProblemText } from './problems'
import { codeOf, isRisk, RiskDialog } from './risks'

export const isUnknown = ({ status, error_code: code }: Publication) =>
  status === 'failed' && code === 'unknown_outcome'

/** Sent to go online right away, but Postiz has not confirmed that it did. */
export const isOnItsWay = ({ mode, status }: Publication) => mode === 'now' && status === 'scheduled'

export function statusKey(publication: Publication): MessageKey {
  if (isUnknown(publication)) return 'publish.status.unknown_outcome'
  if (isOnItsWay(publication)) return 'publish.status.sent'
  return `publish.status.${publication.status}`
}

/** Posted by the user, without Postiz. */
export const isByHand = ({ integration_id: id }: Publication) => id === ''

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
  if (isByHand(publication)) {
    const day = momentOf(publication).toLocaleDateString(language, { dateStyle: 'full' })
    return <p>{t('publish.post.by_hand', { day })}</p>
  }
  if (publication.status === 'draft')
    return (
      <div className="grid justify-items-start gap-2">
        <p>{t('publish.post.draft')}</p>
        <OpenPostiz />
      </div>
    )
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
            busy={remove.isPending}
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

const editPath = ({ id }: Publication) => `/publish?edit=${id}`

/** Another post of this clip on this channel is in the way. */
function ShowOther({ id }: { id: string }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const show = async () => {
    const other = await getPublication(id)
    await navigate(`/publish?view=calendar&day=${dayKey(momentOf(other))}`, {
      state: { focus: true },
    })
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
  const accepted = retry.variables?.accept ?? []
  const details = retry.error instanceof ApiError ? retry.error.data : {}
  return (
    <>
      <Button
        busy={retry.isPending}
        onClick={() => retry.mutate({ id: publication.id, accept: [] })}
      >
        {t(label)}
      </Button>
      {isRisk(retry.error) ? (
        <RiskDialog
          error={retry.error}
          channel={publication.channel_name}
          onCancel={retry.reset}
          onAccept={(risk) => retry.mutate({ id: publication.id, accept: [...accepted, risk] })}
        />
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
              <Link to={editPath(publication)} className="btn btn-secondary">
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
  onFound,
  onDeleted,
}: {
  publication: Publication
  onFound: () => void
  onDeleted: () => void
}) {
  const { t } = useI18n()
  const [forgetting, setForgetting] = useState(false)
  const refresh = useRefreshStatus()
  const remove = useDeletePublication()
  const from = addDays(momentOf(publication), 0)
  const period = { from: from.toISOString(), to: addDays(from, 1).toISOString() }

  /** Following the post is better than forgetting it, so first try to take it over. */
  const look = async (whenNotFound?: () => void) => {
    const current = await refresh.mutateAsync(period).catch(() => null)
    if (current?.some((other) => other.id === publication.id && isUnknown(other))) whenNotFound?.()
    else if (current) onFound()
  }

  return (
    <>
      <PublishError error={refresh.error} />
      {refresh.isSuccess && <p role="status">{t('publish.unknown.still')}</p>}
      <div className="flex flex-wrap gap-2">
        <Button busy={refresh.isPending} onClick={() => void look()}>
          {t(refresh.isPending ? 'publish.calendar.refreshing' : 'publish.unknown.check')}
        </Button>
        <Button busy={refresh.isPending} onClick={() => void look(() => setForgetting(true))}>
          {t('publish.unknown.there')}
        </Button>
        <RetryButton publication={publication} label="publish.unknown.missing" />
      </div>
      {forgetting && (
        <Dialog
          title={t('publish.forget.title')}
          onClose={() => setForgetting(false)}
          footer={
            <>
              <Button onClick={() => setForgetting(false)}>{t('publish.back')}</Button>
              <Button
                variant="danger"
                busy={remove.isPending}
                onClick={() =>
                  remove.mutate({ id: publication.id, localOnly: true }, { onSuccess: onDeleted })
                }
              >
                {t('publish.delete.local')}
              </Button>
            </>
          }
        >
          <PublishError error={remove.error} />
          <p>{t('publish.forget.text', { channel: publication.channel_name })}</p>
        </Dialog>
      )}
    </>
  )
}

/** For the impatient: the app also looks by itself for a while. */
function CheckNow({ publication }: { publication: Publication }) {
  const { t } = useI18n()
  const refresh = useRefreshStatus()
  const now = momentOf(publication).toISOString()
  return (
    <>
      <PublishError error={refresh.error} />
      <Button
        className="justify-self-start"
        busy={refresh.isPending}
        onClick={() => refresh.mutate({ from: now, to: now })}
      >
        {t(refresh.isPending ? 'publish.calendar.refreshing' : 'publish.calendar.refresh')}
      </Button>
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

/** Who sees the post, and the text exactly as it was sent. */
function Content({ publication }: { publication: Publication }) {
  const { t } = useI18n()
  const { title, content, provider, settings } = publication
  return (
    <>
      {!isByHand(publication) && (
        <p className="text-muted">
          {t('publish.post.audience', { audience: t(audienceKey(provider, settings)) })}
        </p>
      )}
      <div
        role="group"
        aria-label={t('publish.post.text')}
        // Long texts scroll, also with the keyboard.
        tabIndex={0}
        className="grid max-h-32 gap-1 overflow-y-auto rounded-tk bg-bg px-3 py-2 break-words whitespace-pre-wrap select-text"
      >
        {title && <p className="font-medium">{title}</p>}
        <p>{content || t('publish.texts.empty')}</p>
      </div>
    </>
  )
}

/** Keeps the keyboard focus in a card when an action makes the used button disappear. */
function useKeepFocus(state: string) {
  const card = useRef<HTMLElement>(null)
  const inside = useRef(false)
  useEffect(() => {
    if (inside.current && document.activeElement === document.body) card.current?.focus()
  }, [state])
  return {
    ref: card,
    tabIndex: -1,
    onFocus: () => {
      inside.current = true
    },
    onBlur: (event: FocusEvent) => {
      if (event.relatedTarget) inside.current = false
    },
  }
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
  const [found, setFound] = useState(false)
  const { channel_name: channel, remote_url: url, status } = publication
  const focus = useKeepFocus(statusKey(publication))
  const canEdit = status !== 'published' && !isOnItsWay(publication)

  return (
    <article
      {...focus}
      aria-label={`${publication.clip_title}, ${channel}`}
      className="grid grid-cols-1 gap-3 rounded-tk border border-line bg-surface p-4 text-sm"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="line-clamp-2 font-semibold break-words">{publication.clip_title}</h3>
          <p className="break-words text-muted">
            {channel} ·{' '}
            {isByHand(publication)
              ? t('publish.figures.by_hand')
              : platformName(publication.provider)}
          </p>
        </div>
        <span
          role="status"
          className={`shrink-0 rounded-full border px-2 py-0.5 text-xs font-medium ${statusColor(publication)}`}
        >
          {t(statusKey(publication))}
        </span>
      </div>
      {found && !isUnknown(publication) && <p role="status">{t('publish.unknown.found')}</p>}
      <Explanation publication={publication} />
      {publication.clip_changed && <p className="text-muted">{t('publish.post.changed')}</p>}
      <Content publication={publication} />
      {publication.provider === 'youtube' && ['scheduled', 'published'].includes(status) && (
        <details>
          <summary className="w-fit cursor-pointer text-xs text-muted">
            {t('publish.related.title')}
          </summary>
          <p className="mt-1 text-xs">{t('publish.related.text')}</p>
        </details>
      )}
      {isOnItsWay(publication) && <CheckNow publication={publication} />}
      {isUnknown(publication) && (
        <UnknownOutcome
          publication={publication}
          onFound={() => setFound(true)}
          onDeleted={onDeleted}
        />
      )}
      {status === 'failed' && !isUnknown(publication) && <Retry publication={publication} />}
      {!isBusy(publication) && (
        <div className="flex flex-wrap items-center gap-2">
          {url && isWebAddress(url) && <ExternalLink url={url} label={t('publish.post.open')} />}
          {canEdit && (
            <Link
              to={editPath(publication)}
              aria-label={t('publish.post.edit.label', { channel })}
              className="btn btn-secondary"
            >
              {t('publish.post.edit')}
            </Link>
          )}
          {!isUnknown(publication) && (
            <Button
              variant="quiet"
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
