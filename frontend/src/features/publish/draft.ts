import { useCallback, useState } from 'react'

import type {
  ApprovedClip,
  Channel,
  ChannelSettings,
  Mode,
  Publication,
  PublishItem,
  Suggestion,
} from '../../api/publish'
import type { MessageKey } from '../../i18n'
import { dayKey, timeKey } from './dates'
import { partOf, type Planned, type Spread } from './spread'
import { addPart, mergeText, parseHashtags, splitText, type PostText } from './text'

/** What the user filled in. Everything absent follows from the suggestion or a safe default. */
export interface Draft {
  clipIds: string[]
  channelIds: string[]
  /** Text for every channel, per clip. */
  shared: Record<string, PostText>
  /** Text for one channel, by `textKey`. */
  own: Record<string, PostText>
  contribution: string
  settings: Record<string, ChannelSettings>
  mode: Mode
  day: string
  time: string
  /** How several clips are spread, counted from `day`. */
  spread: Spread
  /** For `weekdays`: 0 is Sunday. */
  weekdays: number[]
  /** Moments the user changed by hand, per clip. */
  dates: Record<string, Planned>
  series: boolean
  /** With {part} and {total}. */
  seriesText: string
}

export const EMPTY_DRAFT: Draft = {
  clipIds: [],
  channelIds: [],
  shared: {},
  own: {},
  contribution: '',
  settings: {},
  mode: 'draft',
  day: '',
  time: '',
  spread: 'same',
  weekdays: [],
  dates: {},
  series: false,
  seriesText: '',
}

/** Survives a visit to another screen, so half-written texts are not lost. */
let kept = EMPTY_DRAFT

export type UpdateDraft = (change: (draft: Draft) => Partial<Draft>) => void

export function useDraft(): [Draft, UpdateDraft] {
  const [draft, setDraft] = useState(kept)
  const update = useCallback<UpdateDraft>((change) => {
    kept = { ...kept, ...change(kept) }
    setDraft(kept)
  }, [])
  return [draft, update]
}

export const textKey = (clipId: string, channelId: string) => `${clipId}:${channelId}`

export const toggled = (ids: string[], id: string) =>
  ids.includes(id) ? ids.filter((other) => other !== id) : [...ids, id]

export const canPostTo = (channel: Channel) =>
  channel.supported && !channel.disabled && !channel.refresh_needed

export function isFromOthers({ source }: ApprovedClip) {
  const basis = source?.rights?.basis
  return basis !== undefined && basis !== 'own'
}

/** The user can add the remaining suggested hashtags with one click. */
const PREFILLED_HASHTAGS = 3

export const suggestedHashtags = (suggestion: Suggestion | undefined) =>
  parseHashtags(suggestion?.hashtags.join(' ') ?? '')

const withoutEnding = (text: string, ending: string) =>
  ending && text.endsWith(ending) ? text.slice(0, -ending.length).trimEnd() : text

export const suggestedText = (
  clip: ApprovedClip,
  suggestion: Suggestion | undefined,
): PostText => ({
  title: suggestion?.title || clip.title,
  // The credit follows from the rights. A copy here would stay when it changes.
  content: withoutEnding(suggestion?.content ?? '', suggestion?.attribution ?? ''),
  hashtags: suggestedHashtags(suggestion).slice(0, PREFILLED_HASHTAGS).join(' '),
})

export const sharedText = (
  draft: Draft,
  clip: ApprovedClip,
  suggestion: Suggestion | undefined,
): PostText => draft.shared[clip.id] ?? suggestedText(clip, suggestion)

/** The credit that belongs to the rights of the video. It has to be in the post as it is. */
const creditOf = (clip: ApprovedClip) =>
  isFromOthers(clip) ? (clip.source?.rights?.attribution ?? '') : ''

/** Nobody sees more than intended until the user chooses so. */
export function defaultSettings(provider: string): ChannelSettings {
  switch (provider) {
    case 'youtube':
      return { type: 'private' }
    case 'instagram':
    case 'instagram-standalone':
      return { post_type: 'post' }
    case 'tiktok':
    case 'tiktok-business':
      return {
        privacy_level: 'SELF_ONLY',
        comment: false,
        duet: false,
        stitch: false,
        brand_organic_toggle: false,
        brand_content_toggle: false,
        content_posting_method: 'DIRECT_POST',
      }
    default:
      return {}
  }
}

export const settingsOf = (draft: Draft, channel: Channel): ChannelSettings => ({
  ...defaultSettings(channel.provider),
  ...draft.settings[channel.id],
})

/** Who will see a post, for the summary and the confirmation. */
export function audienceKey(provider: string, settings: ChannelSettings): MessageKey {
  switch (provider) {
    case 'youtube':
      return `publish.youtube.type.${settings.type as 'public' | 'unlisted' | 'private'}`
    case 'instagram':
    case 'instagram-standalone':
      return settings.post_type === 'story' ? 'publish.audience.story' : 'publish.audience.followers'
    case 'tiktok':
    case 'tiktok-business':
      return settings.content_posting_method === 'UPLOAD'
        ? 'publish.audience.tiktok_inbox'
        : `publish.tiktok.privacy.${settings.privacy_level as 'SELF_ONLY'}`
    default:
      return 'publish.audience.account'
  }
}

/** The form as it was filled in for a post, to send a changed version of it. */
export function draftOf(publication: Publication, clip: ApprovedClip): Draft {
  const { integration_id: channelId, scheduled_at: planned } = publication
  const moment = planned ? new Date(planned) : null
  return {
    ...EMPTY_DRAFT,
    clipIds: [clip.id],
    channelIds: [channelId],
    shared: {
      [clip.id]: {
        title: publication.title || clip.title,
        ...splitText(publication.content, creditOf(clip)),
      },
    },
    contribution: publication.own_contribution,
    settings: { [channelId]: publication.settings },
    // A draft can have been planned in Postiz since.
    mode: publication.status === 'scheduled' ? 'schedule' : publication.mode,
    day: moment ? dayKey(moment) : '',
    time: moment ? timeKey(moment) : '',
  }
}

/** One post: a clip on a channel, with the text exactly as it goes out. */
export interface Post {
  clip: ApprovedClip
  channel: Channel
  text: PostText
  /** As it goes out, with the part of the series in it. */
  title: string
  /** Has its own text instead of the shared one. */
  adjusted: boolean
  content: string
  contentLength: number
  titleLength: number
}

export function buildPosts(
  draft: Draft,
  clips: ApprovedClip[],
  channels: Channel[],
  suggestions: Record<string, Suggestion | undefined>,
): Post[] {
  return clips.flatMap((clip, index) => {
    const part = partOf(draft, index, clips.length)
    const suggestion = suggestions[clip.id]
    return channels.map((channel) => {
      const own = draft.own[textKey(clip.id, channel.id)]
      const text = own ?? sharedText(draft, clip, suggestion)
      const hasTitle = channel.title_limit !== null
      const title = addPart(text.title.trim(), hasTitle ? part : '')
      const content = mergeText(
        { ...text, content: addPart(text.content.trim(), hasTitle ? '' : part) },
        creditOf(clip),
      )
      return {
        clip,
        channel,
        text,
        title,
        adjusted: own !== undefined,
        content,
        // Postiz counts UTF-16 units, but YouTube counts whole characters in a title.
        contentLength: content.length,
        titleLength: [...title].length,
      }
    })
  })
}

export const toItems = (draft: Draft, posts: Post[]): PublishItem[] =>
  posts.map(({ clip, channel, title, content }) => ({
    clip_id: clip.id,
    integration_id: channel.id,
    content,
    ...(channel.title_limit !== null && { title }),
    settings: settingsOf(draft, channel),
  }))

const PLATFORMS: Record<string, string> = {
  youtube: 'YouTube',
  tiktok: 'TikTok',
  'tiktok-business': 'TikTok',
  instagram: 'Instagram',
  'instagram-standalone': 'Instagram',
  facebook: 'Facebook',
  linkedin: 'LinkedIn',
  'linkedin-page': 'LinkedIn',
  gmb: 'Google Business',
  devto: 'Dev.to',
  wordpress: 'WordPress',
}

/** Names of types the app cannot post to come from Postiz, such as `google-business`. */
export const platformName = (provider: string) =>
  PLATFORMS[provider] ??
  provider
    .split('-')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
