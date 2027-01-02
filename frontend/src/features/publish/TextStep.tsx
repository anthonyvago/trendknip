import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { mediaUrl } from '../../api/client'
import { GENERATED } from '../../api/generate'
import { useExportMedia, useJobMedia } from '../../api/clips'
import {
  suggestionQuery,
  type ApprovedClip,
  type Problem,
  type Suggestion,
} from '../../api/publish'
import { formatDuration } from '../../app/format'
import { Button, Card, TextInput } from '../../components/ui'
import { Credit } from '../projects/Credit'
import { useI18n } from '../../i18n'
import {
  isFromOthers,
  platformName,
  sharedText,
  suggestedHashtags,
  suggestedText,
  textKey,
  type Draft,
  type Post,
  type UpdateDraft,
} from './draft'
import { CheckedField, PublishError, TextArea } from './parts'
import { useProblemText } from './problems'
import { parseHashtags, type PostText } from './text'

/** Plays what is published: the exported file, or else that part of the original video. */
function ClipPlayer({ clip }: { clip: ApprovedClip }) {
  const { t } = useI18n()
  const exported = clip.exports.find((file) => file.exists && file.is_current)
  const file = useExportMedia(exported?.id)
  const isFile = file.data !== undefined
  const hasVideo = clip.source?.file_state === 'present'
  const media = useJobMedia(clip.job_id, hasVideo && (!exported || file.isError)).data
  const fragment = media?.video_url && `${mediaUrl(media.video_url)}#t=${clip.start_s},${clip.end_s}`
  const help = isFile ? 'file' : media && !fragment ? 'preparing' : 'help'
  return (
    <figure className="w-48 shrink-0">
      <video
        src={isFile ? mediaUrl(file.data.video_url) : (fragment ?? undefined)}
        poster={!isFile && clip.thumbnail_url ? mediaUrl(clip.thumbnail_url) : undefined}
        controls
        preload={isFile ? 'metadata' : 'none'}
        aria-label={t('publish.player', { title: clip.title })}
        className={`rounded-tk bg-bg ${isFile && exported?.ratio === '9:16' ? 'w-44' : 'w-full'}`}
        style={{ aspectRatio: (isFile && exported ? exported.ratio : '16:9').replace(':', ' / ') }}
      />
      <figcaption className="mt-1.5 text-xs text-muted">{t(`publish.player.${help}`)}</figcaption>
    </figure>
  )
}

/** Title, text, and hashtags, for all channels or for one. */
function TextFields({
  text,
  onChange,
  titleFor,
  titles,
  suggestions,
  contentError,
  titleError,
}: {
  text: PostText
  onChange: (text: PostText) => void
  /** Channels that show a title, or null when none does. */
  titleFor: string | null
  /** Other titles to choose from. */
  titles: string[]
  suggestions: string[]
  contentError?: string
  titleError?: string
}) {
  const { t } = useI18n()
  const used = parseHashtags(text.hashtags).map((tag) => tag.toLowerCase())
  const otherTitles = titles.filter((title) => title !== text.title.trim())
  const unused = suggestions.filter((tag) => !used.includes(tag.toLowerCase()))

  return (
    <div className="grid gap-4">
      {titleFor !== null && (
        <CheckedField
          label={t('publish.texts.name')}
          help={titleFor && t('publish.texts.name.help', { channels: titleFor })}
          error={titleError}
        >
          {(control) => (
            <TextInput
              {...control}
              className="aria-invalid:border-bad"
              value={text.title}
              onChange={(event) => onChange({ ...text, title: event.target.value })}
            />
          )}
        </CheckedField>
      )}
      {titleFor !== null && otherTitles.length > 0 && (
        <div className="-mt-2 grid justify-items-start gap-1 text-sm">
          <p className="text-xs text-muted">{t('publish.texts.titles')}</p>
          {otherTitles.map((title) => (
            <button
              key={title}
              type="button"
              className="cursor-pointer text-left break-words underline decoration-muted underline-offset-4 hover:decoration-text"
              onClick={() => onChange({ ...text, title })}
            >
              {title}
            </button>
          ))}
        </div>
      )}
      <CheckedField label={t('publish.texts.content')} error={contentError}>
        {(control) => (
          <TextArea
            {...control}
            rows={4}
            value={text.content}
            onChange={(event) => onChange({ ...text, content: event.target.value })}
          />
        )}
      </CheckedField>
      <div className="grid gap-2">
        <CheckedField
          label={t('publish.texts.hashtags')}
          help={t('publish.texts.hashtags.help')}
        >
          {(control) => (
            <TextInput
              {...control}
              spellCheck={false}
              value={text.hashtags}
              onChange={(event) => onChange({ ...text, hashtags: event.target.value })}
            />
          )}
        </CheckedField>
        {unused.length > 0 && (
          <ul aria-label={t('publish.texts.hashtags.suggested')} className="flex flex-wrap gap-1.5">
            {unused.map((tag) => (
              <li key={tag}>
                <button
                  type="button"
                  aria-label={t('publish.texts.hashtags.add', { tag })}
                  className="cursor-pointer rounded-full border border-line px-2.5 py-0.5 text-xs text-muted hover:border-text hover:text-text"
                  onClick={() =>
                    onChange({ ...text, hashtags: `${text.hashtags} ${tag}`.trimStart() })
                  }
                >
                  <span aria-hidden>+ </span>
                  {tag}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

/** One channel: how long the text is there, what it looks like, and its own version. */
function ChannelText({
  post,
  single,
  update,
  problems,
}: {
  post: Post
  single: boolean
  update: UpdateDraft
  problems: Problem[]
}) {
  const { t, language } = useI18n()
  const problemText = useProblemText()
  const queries = useQueryClient()
  const [error, setError] = useState<unknown>(null)
  const [suggestions, setSuggestions] = useState<string[]>([])
  const { clip, channel, text, adjusted, content, contentLength } = post
  const key = textKey(clip.id, channel.id)
  const tooLong = contentLength > channel.text_limit

  const save = (own: PostText) => update((draft) => ({ own: { ...draft.own, [key]: own } }))
  const useShared = () =>
    update((draft) => ({
      own: Object.fromEntries(Object.entries(draft.own).filter(([other]) => other !== key)),
    }))
  const suggest = async () => {
    setError(null)
    try {
      const suggestion = await queries.fetchQuery(suggestionQuery(clip.id, channel.provider))
      setSuggestions(suggestedHashtags(suggestion))
      save(suggestedText(clip, suggestion))
    } catch (failure) {
      setError(failure)
    }
  }
  const errorFor = (field: string) => {
    const problem = problems.find((p) => p.field === field)
    return problem && problemText(problem, channel.name)
  }

  return (
    <li className="grid grid-cols-1 gap-3 py-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <div className="min-w-full flex-1 min-[1100px]:min-w-0">
          <p className="truncate text-sm font-medium">
            {channel.name}
            <span className="font-normal text-muted"> · {platformName(channel.provider)}</span>
          </p>
          {!single && (
            <p className="text-xs text-muted">
              {t(adjusted ? 'publish.texts.adjusted' : 'publish.texts.uses_shared')}
            </p>
          )}
        </div>
        <p className={`text-xs tabular-nums ${tooLong ? 'font-semibold text-bad' : 'text-muted'}`}>
          {t('publish.texts.count', {
            used: contentLength.toLocaleString(language),
            limit: channel.text_limit.toLocaleString(language),
          })}
        </p>
        {!adjusted && !single && (
          <Button
            aria-label={t('publish.texts.adjust.label', { channel: channel.name })}
            onClick={() => save(text)}
          >
            {t('publish.texts.adjust')}
          </Button>
        )}
      </div>
      {adjusted && (
        <div className="grid gap-4 border-l-2 border-line pl-4">
          <TextFields
            text={text}
            onChange={save}
            titleFor={channel.title_limit === null ? null : ''}
            titles={[...new Set([clip.title, ...clip.titles])]}
            suggestions={suggestions}
            contentError={errorFor('content')}
            titleError={errorFor('title')}
          />
          <PublishError error={error} />
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void suggest()}>
              {t('publish.texts.suggest', { platform: platformName(channel.provider) })}
            </Button>
            <Button variant="quiet" onClick={useShared}>
              {t('publish.texts.unadjust')}
            </Button>
          </div>
        </div>
      )}
      <details className="text-sm">
        <summary className="w-fit cursor-pointer text-xs text-muted hover:text-text">
          {t('publish.texts.preview')}
        </summary>
        <div className="mt-2 grid gap-2 rounded-tk bg-bg px-3 py-2 break-words whitespace-pre-wrap">
          {channel.title_limit !== null && <p className="font-medium">{post.title}</p>}
          <p>{content || t('publish.texts.empty')}</p>
        </div>
      </details>
    </li>
  )
}

/** Everything that is written for one clip. */
export function ClipTexts({
  clip,
  posts,
  suggestion,
  suggesting,
  suggestionFailed,
  onSuggestAgain,
  draft,
  single,
  update,
  problems,
}: {
  clip: ApprovedClip
  posts: Post[]
  suggestion: Suggestion | undefined
  suggesting: boolean
  suggestionFailed: boolean
  onSuggestAgain: () => void
  draft: Draft
  /** There is only one post, so there is nothing to share or to adjust. */
  single: boolean
  update: UpdateDraft
  problems: Problem[]
}) {
  const { t } = useI18n()
  const problemText = useProblemText()
  const sharing = posts.filter(({ adjusted }) => !adjusted)
  const titled = sharing.filter(({ channel }) => channel.title_limit !== null)
  const sharedError = (field: string) => {
    for (const { channel } of sharing) {
      const problem = problems.find((p) => p.field === field && p.channelId === channel.id)
      if (problem) return problemText(problem, channel.name)
    }
    return undefined
  }
  const attributionProblem = problems.find(({ field }) => field === 'attribution')

  return (
    <Card>
      <article aria-label={clip.title} className="grid grid-cols-1 gap-5">
        <div className="flex flex-wrap items-start gap-4">
          <ClipPlayer clip={clip} />
          <div className="min-w-48 flex-1">
            <h3 className="font-semibold">{clip.title}</h3>
            <p className="text-xs text-muted">
              {formatDuration(clip.duration_s)} ·{' '}
              <Link to={`/projects/${clip.job_id}`} className="underline">
                {t('publish.clips.from', { source: clip.source?.title ?? '' })}
              </Link>
            </p>
            {suggesting && (
              <p role="status" className="mt-3 text-sm text-muted">
                {t('publish.texts.suggesting')}
              </p>
            )}
            {suggestionFailed && (
              <div role="status" className="mt-3 grid justify-items-start gap-2 text-sm">
                <p>{t('publish.texts.no_suggestion')}</p>
                <Button onClick={onSuggestAgain}>{t('publish.retry')}</Button>
              </div>
            )}
          </div>
        </div>
        {sharing.length > 0 && (
          <div className="grid gap-4">
            <h4 className="text-sm font-semibold">
              {t(single ? 'publish.texts.single' : 'publish.texts.shared')}
            </h4>
            <TextFields
              text={sharedText(draft, clip, suggestion)}
              onChange={(text) =>
                update(({ shared }) => ({ shared: { ...shared, [clip.id]: text } }))
              }
              titleFor={
                titled.length ? titled.map(({ channel }) => channel.name).join(', ') : null
              }
              titles={[...new Set([clip.title, ...clip.titles])]}
              suggestions={suggestedHashtags(suggestion)}
              contentError={sharedError('content')}
              titleError={sharedError('title')}
            />
          </div>
        )}
        {clip.provider === GENERATED && (
          <div className="grid gap-1 rounded-tk border border-line px-4 py-3 text-sm">
            <h4 className="font-semibold">{t('generate.publish.title')}</h4>
            <p className="text-xs text-muted">{t('generate.publish.text')}</p>
          </div>
        )}
        {isFromOthers(clip) && (
          <div className="grid gap-1.5 rounded-tk border border-line px-4 py-3">
            <Credit source={clip.source!} />
            <p className={`text-xs ${attributionProblem ? 'text-bad' : 'text-muted'}`}>
              {attributionProblem
                ? problemText(attributionProblem)
                : clip.source?.rights?.attribution && t('publish.credit.help')}
            </p>
          </div>
        )}
        <div>
          <h4 className="text-sm font-semibold">{t('publish.texts.per_channel')}</h4>
          <ul className="divide-y divide-line">
            {posts.map((post) => (
              <ChannelText
                key={post.channel.id}
                post={post}
                single={single}
                update={update}
                problems={problems.filter(({ channelId }) => channelId === post.channel.id)}
              />
            ))}
          </ul>
        </div>
      </article>
    </Card>
  )
}
