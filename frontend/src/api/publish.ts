import {
  queryOptions,
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'
import { useEffect } from 'react'

import { ApiError, request } from './client'
import { clipsQuery, type Clip } from './clips'
import { useJobs, type Source } from './projects'

/** See docs/API.md, "Publish". */
export interface Channel {
  id: string
  name: string
  provider: string
  picture: string | null
  disabled: boolean
  refresh_needed: boolean
  supported: boolean
  text_limit: number
  title_limit: number | null
}

export type Mode = 'draft' | 'schedule' | 'now'
export type PublicationStatus =
  | 'pending'
  | 'uploaded'
  | 'draft'
  | 'scheduled'
  | 'published'
  | 'failed'

export interface Publication {
  id: string
  export_id: string
  clip_id: string
  clip_title: string
  integration_id: string
  channel_name: string
  provider: string
  mode: Mode
  content: string
  title: string
  settings: ChannelSettings
  own_contribution: string
  scheduled_at: string | null
  status: PublicationStatus
  error_code: string | null
  error: string | null
  remote_url: string | null
  /** Upload, 0..1. */
  progress: number | null
  /** When Postiz accepts posts again, with `rate_limited`. */
  retry_at: string | null
  created_at: string
  /** The clip looks or sounds different now than in this post. */
  clip_changed: boolean
}

export type ChannelSettings = Record<string, string | boolean>

export interface PublishItem {
  clip_id: string
  integration_id: string
  content: string
  title?: string
  settings?: ChannelSettings
  /** Its own moment, when clips are spread over days. */
  scheduled_at?: string
}

export interface PublishRequest {
  mode: Mode
  scheduled_at?: string
  confirmed?: boolean
  own_contribution?: string
  items: PublishItem[]
  /** The post this is a changed version of. */
  replaces?: string
  /** Risks of replacing that the user agreed to, by their error code. */
  accept?: string[]
}

/** `clipId` and `channelId` are absent for a problem with the whole request. */
export interface Problem {
  clipId?: string
  channelId?: string
  field: string
  code: string
  limit?: number
}

export interface Suggestion {
  title: string
  content: string
  /** Not part of `content`. */
  hashtags: string[]
  /** The last line of `content` when attribution is required, else empty. */
  attribution: string
}

export interface ApprovedClip extends Clip {
  source: Source | null
  thumbnail_url: string | null
}

const KEY = 'publish'

/** Posts of a project that still have to go online, or wait as a draft. */
export const useWaitingPosts = (sourceId: string) =>
  useQuery({
    queryKey: [KEY, 'waiting', sourceId],
    queryFn: () => request<Publication[]>('GET', `/api/sources/${sourceId}/posts`),
    gcTime: 0,
  })

/** Approved clips of every project, in the order of the projects. */
export function useApprovedClips() {
  const jobs = useJobs()
  const done =
    jobs.data?.filter(({ status, approved_count }) => status === 'done' && approved_count > 0) ?? []
  const lists = useQueries({ queries: done.map(({ id }) => clipsQuery(id)) })
  const complete = jobs.data !== undefined && lists.every(({ data }) => data)
  return {
    clips: complete
      ? done.flatMap(({ source, thumbnail_url }, index) =>
          lists[index]!.data!.filter(
            ({ status }) => status === 'kept' || status === 'exported',
          ).map((clip): ApprovedClip => ({ ...clip, source, thumbnail_url })),
        )
      : undefined,
    error: jobs.error ?? lists.find(({ error }) => error)?.error ?? null,
    retry: () => Promise.all([jobs, ...lists].map(({ refetch }) => refetch())),
  }
}

export const useChannels = () =>
  useQuery({
    queryKey: [KEY, 'channels'],
    queryFn: () => request<Channel[]>('GET', '/api/publish/channels'),
    retry: false,
  })

export const suggestionQuery = (clipId: string, provider: string) =>
  queryOptions({
    queryKey: [KEY, 'suggestion', clipId, provider],
    queryFn: () =>
      request<Suggestion>('POST', '/api/publish/suggest', { clip_id: clipId, provider }),
    staleTime: Infinity,
    retry: false,
  })

function toProblems(items: PublishItem[], raw: unknown): Problem[] {
  const list = raw as { index: number; field: string; code: string; limit: number | null }[]
  return list.map(({ index, field, code, limit }) => ({
    clipId: items[index]?.clip_id,
    channelId: items[index]?.integration_id,
    field,
    code,
    limit: limit ?? undefined,
  }))
}

export const validationQuery = (body: PublishRequest) =>
  queryOptions({
    queryKey: [KEY, 'validation', body],
    queryFn: async () => {
      const answer = await request<{ problems: unknown }>('POST', '/api/publish/validate', body)
      return toProblems(body.items, answer.problems)
    },
    gcTime: 0,
    retry: false,
  })

export type PublishResult = { publications: Publication[] } | { problems: Problem[] }

/** Problems that only show up at the last moment are an answer, not a failure. */
export function usePublish() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: async (body: PublishRequest): Promise<PublishResult> => {
      try {
        return { publications: await request<Publication[]>('POST', '/api/publish', body) }
      } catch (error) {
        if (error instanceof ApiError && error.code === 'validation_failed')
          return { problems: toProblems(body.items, error.data.problems) }
        throw error
      }
    },
    onSettled: () => void queries.invalidateQueries({ queryKey: [KEY, 'calendar'] }),
  })
}

export const isBusy = (publication: Publication) =>
  publication.status === 'pending' || publication.status === 'uploaded'

const postKey = (id: string) => [KEY, 'post', id]

/** Follow publications until each has a final status. */
export const usePublications = (started: Publication[]) =>
  useQueries({
    queries: started.map((publication) => ({
      queryKey: postKey(publication.id),
      queryFn: () => getPublication(publication.id),
      initialData: publication,
      refetchInterval: ({ state }: { state: { data?: Publication } }) =>
        state.data && isBusy(state.data) ? 1000 : false,
    })),
    combine: (results) => results.map((result) => result.data),
  })

async function getCalendar(from: string, to: string, refresh = false) {
  const query = new URLSearchParams({ from, to, refresh: String(refresh) })
  return request<Publication[]>('GET', `/api/publish/calendar?${query}`)
}

/** One post as it was when the user started to edit it. */
export const useEditedPublication = (id: string) =>
  useQuery({
    queryKey: [KEY, 'edited', id],
    queryFn: () => getPublication(id),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  })

export const useCalendar = (from: string, to: string) =>
  useQuery({
    queryKey: [KEY, 'calendar', from, to],
    queryFn: () => getCalendar(from, to),
    placeholderData: (previous) => previous,
    refetchInterval: ({ state }) => (state.data?.some(isBusy) ? 2000 : false),
  })

const showChanges = (queries: QueryClient) =>
  Promise.all([
    queries.invalidateQueries({ queryKey: [KEY, 'calendar'] }),
    queries.invalidateQueries({ queryKey: [KEY, 'post'] }),
  ])

/** Ask Postiz for the current status of everything in a period. */
export function useRefreshStatus() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: ({ from, to }: { from: string; to: string }) => getCalendar(from, to, true),
    onSuccess: () => showChanges(queries),
  })
}

const WATCH_EVERY_MS = 10_000
const WATCH_FOR_MS = 5 * 60 * 1000

/** Postiz does not tell when a post is online, so ask for a while. */
export function useWatchUntilOnline(waiting: boolean) {
  const { mutate } = useRefreshStatus()
  useEffect(() => {
    if (!waiting) return
    const start = Date.now()
    const timer = setInterval(() => {
      if (Date.now() - start > WATCH_FOR_MS) return clearInterval(timer)
      const now = new Date().toISOString()
      mutate({ from: now, to: now })
    }, WATCH_EVERY_MS)
    return () => clearInterval(timer)
  }, [waiting, mutate])
}

export function useRetryPublication() {
  const queries = useQueryClient()
  return useMutation({
    /** `accept` holds the risks the user agreed to, by their error code. */
    mutationFn: ({ id, accept }: { id: string; accept: string[] }) =>
      request<Publication>('POST', `/api/publish/${id}/retry`, { accept }),
    onSuccess: (publication) => {
      queries.setQueryData(postKey(publication.id), publication)
      return showChanges(queries)
    },
  })
}

export function useDeletePublication() {
  const queries = useQueryClient()
  return useMutation({
    /** With `localOnly` Postiz is not told, so a planned post there stays planned. */
    mutationFn: ({ id, localOnly }: { id: string; localOnly: boolean }) =>
      request<void>('DELETE', `/api/publish/${id}${localOnly ? '?local_only=true' : ''}`),
    onSuccess: () =>
      Promise.all([
        queries.invalidateQueries({ queryKey: [KEY, 'calendar'] }),
        queries.invalidateQueries({ queryKey: ['results'] }),
      ]),
    // The backend may have found out that the post is online by now.
    onError: () => showChanges(queries),
  })
}

export const getPublication = (id: string) =>
  request<Publication>('GET', `/api/publish/${id}`)
