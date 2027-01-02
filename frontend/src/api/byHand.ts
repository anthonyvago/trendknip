import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'
import type { Publication } from './publish'

/** See docs/API.md, "Posting without Postiz". */
export interface PostTexts {
  title: string
  /** Everything for the text field, with the credit and the hashtags. */
  content: string
  /** Changed by the user. */
  edited: boolean
  /** Has to be in the text, or empty. */
  attribution: string
  /** Null where the platform has no title. */
  title_limit: number | null
  text_limit: number
}

export type OwnTexts = Pick<PostTexts, 'title' | 'content'>

export const PLATFORMS = ['youtube', 'tiktok', 'instagram', 'facebook', 'linkedin'] as const
export type Platform = (typeof PLATFORMS)[number]

const path = (clipId: string, platform: Platform) => `/api/publish/texts/${clipId}/${platform}`
const textsKey = (clipId: string, platform: Platform) => ['publish', 'texts', clipId, platform]
const POSTS = ['publish', 'calendar', 'all']

/** The title of a clip can change in the editor, so this is asked again on every visit. */
export const usePostTexts = (clipId: string, platform: Platform) =>
  useQuery({
    queryKey: textsKey(clipId, platform),
    queryFn: () => request<PostTexts>('GET', path(clipId, platform)),
  })

/** Remembers the texts of the user, or with null goes back to the suggestion. */
export function useSaveTexts(clipId: string, platform: Platform) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (texts: OwnTexts | null) =>
      texts
        ? request<PostTexts>('PUT', path(clipId, platform), texts)
        : request<PostTexts>('DELETE', path(clipId, platform)),
    onSuccess: (texts) => queries.setQueryData(textsKey(clipId, platform), texts),
  })
}

/** Every post that is online, however it got there. */
export const useOnline = () =>
  useQuery({
    queryKey: POSTS,
    queryFn: () => request<Publication[]>('GET', '/api/publish/calendar'),
    select: (posts) => posts.filter(({ status }) => status === 'published'),
  })

export function useRecordPost() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (post: { clip_id: string; platform: Platform; posted_at: string }) =>
      request<Publication>('POST', '/api/publish/by-hand', post),
    onSuccess: () =>
      Promise.all([
        queries.invalidateQueries({ queryKey: ['publish', 'calendar'] }),
        queries.invalidateQueries({ queryKey: ['results'] }),
      ]),
  })
}
