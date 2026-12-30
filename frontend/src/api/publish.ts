import {
  queryOptions,
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'

import { ApiError, request } from './client'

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
}

export type ChannelSettings = Record<string, string | boolean>

export interface PublishItem {
  clip_id: string
  integration_id: string
  content: string
  title?: string
  settings?: ChannelSettings
}

export interface PublishRequest {
  mode: Mode
  scheduled_at?: string
  confirmed?: boolean
  own_contribution?: string
  items: PublishItem[]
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

export interface Rights {
  basis: 'own' | 'permission' | 'creative_commons'
  attribution: string
}

interface ClipExport {
  id: string
  path: string
  exists: boolean
}

interface JobAnswer {
  id: string
  status: string
  clip_count: number
  thumbnail_url: string | null
  source: { title: string; rights: Rights | null } | null
}

interface ClipAnswer {
  id: string
  job_id: string
  start_s: number
  end_s: number
  duration_s: number
  title: string
  status: 'candidate' | 'kept' | 'discarded' | 'exported'
  exports: ClipExport[]
}

export interface ApprovedClip extends ClipAnswer {
  source_title: string
  thumbnail_url: string | null
  rights: Rights | null
}

const KEY = 'publish'

async function getApprovedClips(): Promise<ApprovedClip[]> {
  const jobs = await request<JobAnswer[]>('GET', '/api/jobs')
  const perJob = await Promise.all(
    jobs
      .filter((job) => job.status === 'done')
      .map(async (job) => {
        const clips = await request<ClipAnswer[]>('GET', `/api/jobs/${job.id}/clips`)
        return clips
          .filter((clip) => clip.status === 'kept' || clip.status === 'exported')
          .map((clip) => ({
            ...clip,
            source_title: job.source?.title ?? '',
            thumbnail_url: job.thumbnail_url,
            rights: job.source?.rights ?? null,
          }))
      }),
  )
  return perJob.flat()
}

export const useApprovedClips = () =>
  useQuery({ queryKey: [KEY, 'clips'], queryFn: getApprovedClips })

export const useClipVideo = (jobId: string) =>
  useQuery({
    queryKey: [KEY, 'media', jobId],
    queryFn: () => request<{ video_url: string | null }>('GET', `/api/jobs/${jobId}/media`),
    // Without an address, a copy that this browser can play is still being made.
    refetchInterval: ({ state }) => (state.data?.video_url === null ? 2000 : false),
    staleTime: 60 * 60 * 1000,
  })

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
export const usePublish = () =>
  useMutation({
    mutationFn: async (body: PublishRequest): Promise<PublishResult> => {
      try {
        return { publications: await request<Publication[]>('POST', '/api/publish', body) }
      } catch (error) {
        if (error instanceof ApiError && error.code === 'validation_failed')
          return { problems: toProblems(body.items, error.data.problems) }
        throw error
      }
    },
  })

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
    onSuccess: () => queries.invalidateQueries({ queryKey: [KEY, 'calendar'] }),
    // The backend may have found out that the post is online by now.
    onError: () => showChanges(queries),
  })
}

export const getPublication = (id: string) =>
  request<Publication>('GET', `/api/publish/${id}`)

interface ExportTask {
  id: string
  status: 'queued' | 'running' | 'done' | 'failed' | 'cancelled'
  error_code: string | null
}

/** Render a clip and wait for the file. */
export function useExportClip() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: async (clipId: string) => {
      const started = await request<ExportTask>('POST', `/api/clips/${clipId}/export`)
      let task: ExportTask | undefined = started
      while (task && (task.status === 'queued' || task.status === 'running')) {
        await new Promise((resolve) => setTimeout(resolve, 1000))
        const tasks: ExportTask[] = await request('GET', '/api/exports/tasks')
        task = tasks.find(({ id }) => id === started.id)
      }
      if (task?.status === 'failed') throw new ApiError(0, task.error_code ?? 'unknown', '')
    },
    onSuccess: () =>
      Promise.all([
        queries.invalidateQueries({ queryKey: [KEY, 'clips'] }),
        queries.invalidateQueries({ queryKey: [KEY, 'validation'] }),
      ]),
  })
}
