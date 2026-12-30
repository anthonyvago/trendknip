import type { Problem } from '../../api/publish'
import { formatBytes } from '../../app/format'
import { hasMessage, useI18n } from '../../i18n'
import { toMoment } from './dates'
import type { Draft, Post } from './draft'

/** What the interface can see for itself, while the user is still typing. */
export function localProblems(draft: Draft, posts: Post[], now: Date): Problem[] {
  const problems: Problem[] = posts.flatMap(({ clip, channel, contentLength, titleLength }) => {
    const target = { clipId: clip.id, channelId: channel.id }
    const { text_limit: textLimit, title_limit: titleLimit } = channel
    return [
      ...(contentLength > textLimit
        ? [{ ...target, field: 'content', code: 'text_too_long', limit: textLimit }]
        : []),
      ...(titleLimit !== null && titleLength > titleLimit
        ? [{ ...target, field: 'title', code: 'title_too_long', limit: titleLimit }]
        : []),
    ]
  })
  const moment = draft.mode === 'schedule' ? toMoment(draft.day, draft.time, now) : now
  if (typeof moment === 'string') problems.push({ field: 'scheduled_at', code: moment })
  return problems
}

/** Problems of the clip itself come back once per channel, but need solving once. */
const PER_CLIP = ['clip_id', 'attribution']
const PER_REQUEST = ['own_contribution', 'scheduled_at']

/** One entry for everything the user has to solve, local answers first. */
export function mergeProblems(local: Problem[], server: Problem[]): Problem[] {
  const seen = new Set<string>()
  return [...local, ...server].filter(({ clipId, channelId, field, code }) => {
    const target = PER_REQUEST.includes(field)
      ? ['', '']
      : [clipId, PER_CLIP.includes(field) ? '' : channelId]
    const key = JSON.stringify([...target, field, field === 'scheduled_at' ? '' : code])
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

export function useProblemText() {
  const { t, language } = useI18n()
  return ({ code, field, limit }: Problem, channel = ''): string => {
    const key = `publish.problem.${code}`
    return t(hasMessage(key) ? key : 'publish.problem.unknown', {
      channel,
      limit:
        field === 'clip_id'
          ? formatBytes(limit ?? 0, language)
          : (limit ?? 0).toLocaleString(language),
    })
  }
}
