import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { mediaUrl } from '../../api/client'
import {
  suggestionQuery,
  useClipVideo,
  type ApprovedClip,
  type Problem,
  type Suggestion,
} from '../../api/publish'
import { formatDuration } from '../../app/format'
import { Button, Card, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import {
  agreedAttribution,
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

function ClipPlayer({ clip }: { clip: ApprovedClip }) {
  const { t } = useI18n()
  const media = useClipVideo(clip.job_id).data
  const url = media?.video_url
  return (
    <figure className="w-48 shrink-0">
      <video
        // The browser plays only this part of the source video.
        src={url ? `${mediaUrl(url)}#t=${clip.start_s},${clip.end_s}` : undefined}
        poster={clip.thumbnail_url ? mediaUrl(clip.thumbnail_url) : undefined}
        controls
        preload="none"
        aria-label={t('publish.player', { title: clip.title })}
        className="aspect-video w-full rounded-tk bg-bg"
      />
      <figcaption className="mt-1.5 text-xs text-muted">{t(media && !url ? 'publish.player.preparing' : 'publish.player.help')}</figcaption>
    </figure>
  )
}

/** Title, text, and hashtags, for all channels or for one. */
function TextFields({
  text,
  onChange,
  titleFor,
  suggestions,
  contentError,
  titleError,
}: {
  text: PostText
  onChange: (text: PostText) => void
  /** Channels that show a title, or null when none does. */
  titleFor: string | null
  suggestions: string[]
  contentError?: string
  titleError?: string
}) {
  const { t } = useI18n()
  const used = parseHashtags(text.hashtags).map((tag) => tag.toLowerCase())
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
                  + {tag}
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
  update,
  problems,
}: {
  post: Post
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
          <p className="text-xs text-muted">
            {t(adjusted ? 'publish.texts.adjusted' : 'publish.texts.uses_shared')}
          </p>
        </div>
        <p className={`text-xs tabular-nums ${tooLong ? 'font-semibold text-bad' : 'text-muted'}`}>
          {t('publish.texts.count', {
            used: contentLength.toLocaleString(language),
            limit: channel.text_limit.toLocaleString(language),
          })}
        </p>
        {!adjusted && (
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
        <p className="mt-2 rounded-tk bg-bg px-3 py-2 break-words whitespace-pre-wrap">
          {content || t('publish.texts.empty')}
        </p>
      </details>
    </li>
  )
}

/** The agreed credit is fixed. Without one, the user can still name the maker. */
function Attribution({
  clip,
  agreed,
  added,
  onChange,
  problem,
}: {
  clip: ApprovedClip
  agreed: string
  added: string
  onChange: (text: string) => void
  problem: string | undefined
}) {
  const { t } = useI18n()
  const fixed = agreed !== '' || clip.rights?.basis === 'creative_commons'
  return (
    <CheckedField
      label={t('publish.attribution')}
      help={t(fixed ? 'publish.attribution.fixed' : 'publish.attribution.optional')}
      error={problem}
    >
      {(control) => (
        <TextArea
          {...control}
          rows={2}
          readOnly={fixed}
          className="read-only:border-dashed"
          value={agreed || added}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </CheckedField>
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
              {t('publish.clips.from', { source: clip.source_title })}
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
            <h4 className="text-sm font-semibold">{t('publish.texts.shared')}</h4>
            <TextFields
              text={sharedText(draft, clip, suggestion)}
              onChange={(text) =>
                update(({ shared }) => ({ shared: { ...shared, [clip.id]: text } }))
              }
              titleFor={
                titled.length ? titled.map(({ channel }) => channel.name).join(', ') : null
              }
              suggestions={suggestedHashtags(suggestion)}
              contentError={sharedError('content')}
              titleError={sharedError('title')}
            />
          </div>
        )}
        {isFromOthers(clip) && (
          <Attribution
            clip={clip}
            agreed={agreedAttribution(clip, suggestion)}
            added={draft.attribution[clip.id] ?? ''}
            onChange={(text) =>
              update(({ attribution }) => ({ attribution: { ...attribution, [clip.id]: text } }))
            }
            problem={attributionProblem && problemText(attributionProblem)}
          />
        )}
        <div>
          <h4 className="text-sm font-semibold">{t('publish.texts.per_channel')}</h4>
          <ul className="divide-y divide-line">
            {posts.map((post) => (
              <ChannelText
                key={post.channel.id}
                post={post}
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
