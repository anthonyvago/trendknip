import type { ReactNode } from 'react'

import type { ApprovedClip, Mode, Problem } from '../../api/publish'
import { Button, Card, Dialog, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { dayKey, formatMoment, formatShort, timeZoneName, toMoment } from './dates'
import {
  audienceKey,
  platformName,
  settingsOf,
  type Draft,
  type Post,
  type UpdateDraft,
} from './draft'
import { CheckedField } from './parts'
import { useProblemText } from './problems'
import { isSpread, momentsOf } from './spread'

/** An own Postiz server can take this few new posts per hour (SPECIFICATION.md, 9.1). */
const POSTS_PER_HOUR = 30

const MODES: Mode[] = ['draft', 'schedule', 'now']

/** Where the posts go and who will see them there. */
function Destinations({ draft, posts }: { draft: Draft; posts: Post[] }) {
  const { t } = useI18n()
  const channels = [...new Map(posts.map(({ channel }) => [channel.id, channel])).values()]
  return (
    <ul className="grid gap-2 text-sm">
      {channels.map((channel) => (
        <li key={channel.id}>
          <span className="font-medium">{channel.name}</span>
          <span className="text-muted"> · {platformName(channel.provider)}</span>
          <span className="block text-xs text-muted">
            {t(audienceKey(channel.provider, settingsOf(draft, channel)))}
          </span>
        </li>
      ))}
    </ul>
  )
}

export function ConfirmNow({
  draft,
  posts,
  onCancel,
  onConfirm,
}: {
  draft: Draft
  posts: Post[]
  onCancel: () => void
  onConfirm: () => void
}) {
  const { t } = useI18n()
  const clips = [...new Set(posts.map(({ clip }) => clip.title))]
  return (
    <Dialog
      title={t('publish.confirm.title')}
      onClose={onCancel}
      footer={
        <>
          <Button onClick={onCancel}>{t('publish.back')}</Button>
          <Button variant="primary" onClick={onConfirm}>
            {t('publish.confirm.action', { count: posts.length })}
          </Button>
        </>
      }
    >
      <p>{t('publish.confirm.text')}</p>
      <div>
        <h3 className="mb-1 font-semibold">{t('publish.clips.title')}</h3>
        <ul>
          {clips.map((title) => (
            <li key={title}>{title}</li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="mb-1 font-semibold">{t('publish.plan.where')}</h3>
        <Destinations draft={draft} posts={posts} />
      </div>
    </Dialog>
  )
}

function Moment({
  draft,
  update,
  problem,
}: {
  draft: Draft
  update: UpdateDraft
  problem: Problem | undefined
}) {
  const { t } = useI18n()
  const problemText = useProblemText()
  return (
    <div className="grid grid-cols-1 gap-3">
      <div className="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] gap-2">
        <CheckedField label={t('publish.plan.day')}>
          {(control) => (
            <TextInput
              {...control}
              type="date"
              className="px-1.5 aria-invalid:border-bad"
              aria-invalid={problem !== undefined}
              min={dayKey(new Date())}
              value={draft.day}
              onChange={(event) => update(() => ({ day: event.target.value }))}
            />
          )}
        </CheckedField>
        <CheckedField label={t('publish.plan.time')}>
          {(control) => (
            <TextInput
              {...control}
              type="time"
              className="px-1.5 aria-invalid:border-bad"
              aria-invalid={problem !== undefined}
              value={draft.time}
              onChange={(event) => update(() => ({ time: event.target.value }))}
            />
          )}
        </CheckedField>
      </div>
      {problem && <p className="text-xs text-bad">{problemText(problem)}</p>}
      <p className="text-xs text-muted">
        {t('publish.plan.zone', { zone: timeZoneName() })}. {t('publish.plan.computer')}
      </p>
    </div>
  )
}

/** What will happen, where, and when, next to the button that does it. */
export function PlanPanel({
  draft,
  update,
  posts,
  clips,
  problems,
  attempted,
  busy,
  onSubmit,
  note,
  children,
}: {
  draft: Draft
  update: UpdateDraft
  posts: Post[]
  clips: ApprovedClip[]
  problems: Problem[]
  /** Problems are only counted after the user tried to continue. */
  attempted: boolean
  busy: boolean
  onSubmit: () => void
  /** What else happens, just above the button. */
  note?: string
  children?: ReactNode
}) {
  const { t, language } = useI18n()
  const problemText = useProblemText()
  const moment = draft.mode === 'schedule' && toMoment(draft.day, draft.time, new Date())
  const spread = isSpread(draft, clips) ? momentsOf(draft, clips, new Date()) : null
  const showProblems = attempted && posts.length > 0 && problems.length > 0
  const describe = (problem: Problem) => {
    const post = posts.find(({ channel }) => channel.id === problem.channelId)
    const clip = posts.find((other) => other.clip.id === problem.clipId)?.clip
    const text = problemText(problem, post?.channel.name)
    return clip ? `${clip.title}: ${text}` : text
  }

  // The button stays in view, also when the plan is longer than the window.
  return (
    <Card className="flex max-h-[calc(100vh-7.5rem-var(--update-bar))] flex-col max-[56rem]:max-h-none !p-0">
      <div className="grid min-h-0 grid-cols-1 gap-5 overflow-y-auto p-5">
        <h2 className="font-display text-lg font-semibold">{t('publish.plan.title')}</h2>
        <fieldset className="grid gap-3">
          <legend className="sr-only">{t('publish.plan.mode')}</legend>
          {MODES.map((mode) => (
            <label key={mode} className="flex cursor-pointer items-start gap-3">
              <input
                type="radio"
                name="publish-mode"
                className="mt-0.5 size-4 shrink-0 accent-accent"
                checked={draft.mode === mode}
                onChange={() => update(() => ({ mode }))}
              />
              <span className="text-sm">
                <span className="block font-medium">{t(`publish.mode.${mode}`)}</span>
                <span className="block text-xs text-muted">{t(`publish.mode.${mode}.help`)}</span>
              </span>
            </label>
          ))}
        </fieldset>
        {draft.mode === 'schedule' && (
          <Moment
            draft={draft}
            update={update}
            problem={problems.find(
              ({ field, clipId }) => field === 'scheduled_at' && !clipId,
            )}
          />
        )}
        {spread && posts.length > 0 && moment !== 'date_required' && (
          <div className="grid gap-2">
            <h3 className="text-sm font-semibold">{t('publish.plan.dates')}</h3>
            <ol className="grid gap-1.5 text-xs">
              {clips.map((clip, index) => {
                const own = spread[index]
                return (
                  <li key={clip.id}>
                    <span className="block font-medium">
                      {own instanceof Date ? formatShort(own, language) : t('publish.plan.no_date')}
                    </span>
                    <span className="block truncate text-muted">{clip.title}</span>
                  </li>
                )
              })}
            </ol>
          </div>
        )}
        {posts.length === 0 ? (
          <p className="text-sm text-muted">{t('publish.plan.empty')}</p>
        ) : (
          <div className="grid gap-2">
            <h3 className="text-sm font-semibold">{t('publish.plan.where')}</h3>
            <Destinations draft={draft} posts={posts} />
            <p className="mt-1 text-xs text-muted">{t('publish.plan.uploads')}</p>
            {posts.length > POSTS_PER_HOUR && (
              <p className="text-xs">{t('publish.plan.many')}</p>
            )}
          </div>
        )}
        {showProblems && (
          <ul className="grid list-disc gap-1 pl-4 text-xs">
            {problems.map((problem) => (
              <li key={JSON.stringify(problem)}>{describe(problem)}</li>
            ))}
          </ul>
        )}
      </div>
      {posts.length > 0 && (
        <div className="grid gap-3 border-t border-line px-5 py-4">
          {showProblems && (
            <p role="alert" className="text-sm font-medium text-bad">
              {t('publish.problems', { count: problems.length })}
            </p>
          )}
          {children}
          <p aria-live="polite" className="text-sm font-medium empty:hidden">
            {!spread &&
              moment instanceof Date &&
              t('publish.plan.when', { moment: formatMoment(moment, language) })}
          </p>
          {note && <p className="text-sm">{note}</p>}
          <Button variant="primary" busy={busy} onClick={onSubmit}>
            {busy
              ? t('publish.submit.busy')
              : t(`publish.submit.${draft.mode}`, { count: posts.length })}
          </Button>
        </div>
      )}
    </Card>
  )
}
