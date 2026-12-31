import { useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import {
  suggestionQuery,
  useChannels,
  usePublish,
  validationQuery,
  type ApprovedClip,
  type Problem,
  type Publication,
  type PublishRequest,
} from '../../api/publish'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { contributionText } from '../rights/contribution'
import { ChannelSettings } from './ChannelSettings'
import { ChannelStep } from './ChannelStep'
import { ClipStep } from './ClipStep'
import { toMoment } from './dates'
import {
  buildPosts,
  canPostTo,
  EMPTY_DRAFT,
  isFromOthers,
  toItems,
  type Draft,
  type Post,
  type UpdateDraft,
} from './draft'
import { EditStep } from './EditStep'
import { CheckedField, PublishError, Step, TextArea } from './parts'
import { ConfirmNow, PlanPanel } from './PlanPanel'
import { localProblems, mergeProblems, useProblemText } from './problems'
import { isRisk, RiskDialog } from './risks'
import { isSpread, momentsOf } from './spread'
import { SpreadStep } from './SpreadStep'
import { ClipTexts } from './TextStep'

function toRequest(draft: Draft, posts: Post[], clips: ApprovedClip[]): PublishRequest {
  const now = new Date()
  const spread = isSpread(draft, clips)
  const moment = draft.mode === 'schedule' && !spread && toMoment(draft.day, draft.time, now)
  const own = new Map(
    spread ? momentsOf(draft, clips, now).map((date, index) => [clips[index]!.id, date]) : [],
  )
  return {
    mode: draft.mode,
    ...(moment instanceof Date && { scheduled_at: moment.toISOString() }),
    ...(posts.some(({ clip }) => isFromOthers(clip)) && {
      own_contribution: draft.contribution.trim(),
    }),
    items: toItems(draft, posts).map((item) => {
      const date = own.get(item.clip_id)
      return { ...item, ...(date instanceof Date && { scheduled_at: date.toISOString() }) }
    }),
  }
}

/** Follows a value once it has been still for a moment, to not check every keystroke. */
function useSettled<T>(value: T): T {
  const [settled, setSettled] = useState(value)
  const fingerprint = JSON.stringify(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(JSON.parse(fingerprint) as T), 400)
    return () => clearTimeout(timer)
  }, [fingerprint])
  return settled
}

function OwnContribution({
  clips,
  draft,
  update,
  problems,
}: {
  clips: ApprovedClip[]
  draft: Draft
  update: UpdateDraft
  problems: Problem[]
}) {
  const i18n = useI18n()
  const { t } = i18n
  const problemText = useProblemText()
  const problem = problems.find(({ field }) => field === 'own_contribution')
  const planned = [
    ...new Set(clips.map(({ source }) => contributionText(source?.rights, i18n)).filter(Boolean)),
  ].join('; ')
  return (
    <Step title={t('publish.others.title')}>
      <div className="grid max-w-prose gap-1 text-sm">
        <p>{t('publish.others.why')}</p>
        <p className="text-muted">
          {t('publish.others.applies', { clips: clips.map(({ title }) => title).join(', ') })}
        </p>
      </div>
      <CheckedField
        label={t('publish.others.question')}
        help={t('publish.others.help')}
        error={problem && problemText(problem)}
      >
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            value={draft.contribution}
            onChange={(event) => update(() => ({ contribution: event.target.value }))}
          />
        )}
      </CheckedField>
      {planned && !draft.contribution && (
        <div className="flex flex-wrap items-center gap-3 text-sm text-muted">
          <p>{t('publish.others.planned', { adds: planned })}</p>
          <Button onClick={() => update(() => ({ contribution: planned }))}>
            {t('publish.others.planned.use')}
          </Button>
        </div>
      )}
    </Step>
  )
}

export function Compose({
  approved,
  draft,
  update,
  onStarted,
  takeFocus = false,
  replaces,
}: {
  approved: ApprovedClip[]
  draft: Draft
  update: UpdateDraft
  onStarted: (publications: Publication[]) => void
  takeFocus?: boolean
  /** The post this is a changed version of. Its clip and channel stay. */
  replaces?: { publication: Publication; onCancel: () => void }
}) {
  const { t } = useI18n()
  const queries = useQueryClient()
  const form = useRef<HTMLDivElement>(null)
  const channelList = useChannels()
  const publish = usePublish()
  const [attempted, setAttempted] = useState(false)
  const [checking, setChecking] = useState(false)
  const [checkError, setCheckError] = useState<unknown>(null)
  const [confirming, setConfirming] = useState(false)
  const [showFirstProblem, setShowFirstProblem] = useState(false)

  // In the order of choosing, which is also the order of a series.
  const clips = draft.clipIds.flatMap((id) => approved.find((clip) => clip.id === id) ?? [])
  // In the order of choosing: the first channel sets the tone of the shared text.
  const channels = draft.channelIds.flatMap(
    (id) =>
      channelList.data?.find((channel) => channel.id === id && (replaces || canPostTo(channel))) ??
      [],
  )
  const provider = channels[0]?.provider

  const suggestions = useQueries({
    queries: clips.map((clip) => ({
      ...suggestionQuery(clip.id, provider ?? ''),
      enabled: provider !== undefined,
    })),
  })
  const suggesting = provider !== undefined && suggestions.some(({ isPending }) => isPending)
  const posts = buildPosts(
    draft,
    clips,
    channels,
    Object.fromEntries(clips.map((clip, index) => [clip.id, suggestions[index]?.data])),
  )

  const request = {
    ...toRequest(draft, posts, clips),
    ...(replaces && { replaces: replaces.publication.id }),
  }
  const validation = useQuery({
    ...validationQuery(useSettled(request)),
    enabled: attempted && posts.length > 0 && !suggesting,
    placeholderData: (previous) => previous,
  })
  const problems = mergeProblems(
    localProblems(draft, posts, new Date()).filter(
      // Nothing is wrong yet while the user still has to choose a date.
      ({ code }) => attempted || code !== 'date_required',
    ),
    (attempted && validation.data) || [],
  )

  useEffect(() => {
    const first =
      showFirstProblem && form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')
    if (!first) return
    first.focus()
    setShowFirstProblem(false)
  }, [showFirstProblem, problems.length])

  useEffect(() => {
    if (takeFocus) form.current?.querySelector<HTMLElement>('h2')?.focus()
  }, [takeFocus])

  /** `accept` holds the risks of replacing a post that the user agreed to. */
  const send = async (accept: string[] = []) => {
    setConfirming(false)
    const result = await publish.mutateAsync({
      ...request,
      ...(draft.mode === 'now' && { confirmed: true }),
      ...(replaces && { accept }),
    })
    if ('publications' in result) {
      update(() => ({ ...EMPTY_DRAFT, channelIds: draft.channelIds }))
      onStarted(result.publications)
    } else {
      queries.setQueryData(validationQuery(request).queryKey, result.problems)
      setShowFirstProblem(true)
    }
  }

  /** Everything is checked before anything leaves the computer. */
  const submit = async () => {
    setAttempted(true)
    setCheckError(null)
    publish.reset()
    if (localProblems(draft, posts, new Date()).length > 0) return setShowFirstProblem(true)
    setChecking(true)
    try {
      const found = await queries.fetchQuery(validationQuery(request))
      if (found.length > 0) setShowFirstProblem(true)
      else if (draft.mode === 'now') setConfirming(true)
      else await send()
    } catch (error) {
      setCheckError(error)
    } finally {
      setChecking(false)
    }
  }

  const fromOthers = clips.filter(isFromOthers)
  const atRisk = replaces && isRisk(publish.error)

  return (
    <div ref={form} className="grid grid-cols-[minmax(0,1fr)_19rem] items-start gap-5 max-[56rem]:grid-cols-1">
      <div className="grid grid-cols-1 gap-5">
        {replaces ? (
          <EditStep clips={clips} {...replaces} problems={problems} />
        ) : (
          <>
            <ClipStep approved={approved} draft={draft} update={update} problems={problems} />
            <ChannelStep draft={draft} update={update} problems={problems} />
          </>
        )}
        {posts.length === 0 ? (
          <Step title={t('publish.texts.title')}>
            <p className="text-sm text-muted">{t('publish.texts.wait')}</p>
          </Step>
        ) : (
          <>
            <h2 className="mt-2 font-display text-lg font-semibold">{t('publish.texts.title')}</h2>
            {clips.map((clip, index) => (
              <ClipTexts
                key={clip.id}
                clip={clip}
                posts={posts.filter((post) => post.clip.id === clip.id)}
                suggestion={suggestions[index]?.data}
                suggesting={suggestions[index]?.isPending ?? false}
                suggestionFailed={suggestions[index]?.isError ?? false}
                onSuggestAgain={() => void suggestions[index]?.refetch()}
                draft={draft}
                single={posts.length === 1}
                update={update}
                problems={problems.filter(({ clipId }) => clipId === clip.id)}
              />
            ))}
            {clips.length > 1 && !replaces && (
              <SpreadStep clips={clips} draft={draft} update={update} problems={problems} />
            )}
            {fromOthers.length > 0 && (
              <OwnContribution
                clips={fromOthers}
                draft={draft}
                update={update}
                problems={problems}
              />
            )}
            <ChannelSettings
              channels={channels}
              draft={draft}
              update={update}
              problems={problems}
            />
          </>
        )}
      </div>
      <aside className="sticky top-5 max-[56rem]:static" aria-label={t('publish.plan.title')}>
        <PlanPanel
          draft={draft}
          update={update}
          posts={posts}
          clips={clips}
          problems={problems}
          attempted={attempted}
          busy={checking || publish.isPending || suggesting}
          onSubmit={() => void submit()}
          note={replaces && t('publish.edit.note')}
        >
          {!atRisk && <PublishError error={checkError ?? publish.error} />}
        </PlanPanel>
      </aside>
      {atRisk && (
        <RiskDialog
          error={publish.error}
          channel={replaces.publication.channel_name}
          onCancel={publish.reset}
          onAccept={(code) =>
            void send([...(publish.variables?.accept ?? []), code]).catch(() => undefined)
          }
        />
      )}
      {confirming && (
        <ConfirmNow
          draft={draft}
          posts={posts}
          onCancel={() => setConfirming(false)}
          onConfirm={() => void send().catch(() => undefined)}
        />
      )}
    </div>
  )
}
