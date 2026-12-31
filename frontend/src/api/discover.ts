import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type InfiniteData,
  type QueryClient,
} from '@tanstack/react-query'

import { request } from './client'

/** See docs/API.md, "Discover". */
export interface FeedVideo {
  video_id: string
  title: string
  channel_id: string
  channel_title: string
  thumbnail_url: string
  published_at: string
  duration_s: number
  view_count: number | null
  license: 'youtube' | 'creativeCommon'
  live_state: 'none' | 'live' | 'upcoming'
  language: string | null
  is_new: boolean
  mark: Mark | null
  /** Clips the user already made of it. */
  clip_count: number
  url: string
}
/** `credit` is what a Creative Commons licence asks for, exactly as it will be stored. */
export type VideoDetails = FeedVideo & { embed_url: string; credit: string | null }
export type Mark = 'seen' | 'saved' | 'hidden'

export type SourceKind = 'popular' | 'topic' | 'channel'
export interface FeedSource {
  id: string
  kind: SourceKind
  label: string
  enabled: boolean
  /** The channel of the user. */
  own: boolean
  params: { region?: string; category_id?: string; query?: string; channel_id?: string }
  last_synced_at: string | null
  last_error: string | null
}
export type NewFeedSource = Pick<FeedSource, 'kind' | 'params'> & { label?: string; own?: boolean }
export type FeedSourcePatch = Partial<Pick<FeedSource, 'label' | 'enabled' | 'params' | 'own'>>

export type FeedView = 'mine' | 'default' | 'saved' | 'hidden'
export interface FeedFilters {
  view: FeedView
  source?: string
  region?: string
  category?: string
  days?: number
  min_duration_s?: number
  language?: string
  license?: string
}

interface FeedPage {
  items: FeedVideo[]
  next_cursor: string | null
  total: number
}

export interface FeedStatus {
  has_key: boolean
  syncing: boolean
  last_synced_at: string | null
  last_error: string | null
  next_sync_at: string | null
  new_count: number
}

export interface Quota {
  search: { used: number; limit: number; reserved: number }
  general: { used: number; limit: number }
  resets_at: string
  max_topics: Record<string, number>
}

export interface HiddenChannel {
  channel_id: string
  /** Null once YouTube's data about the channel is too old to keep. */
  channel_title: string | null
}

export const DISCOVER = ['discover']
const PAGE_SIZE = 24
const FEED = ['discover', 'feed']
const VIDEO = ['discover', 'video']
const STATUS = ['discover', 'status']
const SOURCES = ['discover', 'sources']
const QUOTA = ['discover', 'quota']
const HIDDEN_CHANNELS = ['discover', 'hidden-channels']

function queryOf(filters: Partial<FeedFilters>, others: Record<string, string>) {
  const query = new URLSearchParams(others)
  for (const [name, value] of Object.entries(filters)) {
    if (value !== undefined) query.set(name, String(value))
  }
  return query.toString()
}

function feedPath(filters: FeedFilters, asOf: string, cursor: string | null) {
  const page = { limit: String(PAGE_SIZE), as_of: asOf, ...(cursor && { cursor }) }
  return `/api/discover/feed?${queryOf(filters, page)}`
}

/** The list as it was at `asOf`. It stays the same until the user asks for newer videos. */
export const useFeed = (filters: FeedFilters, asOf: string) =>
  useInfiniteQuery({
    queryKey: [...FEED, filters, asOf],
    queryFn: ({ pageParam, signal }) =>
      request<FeedPage>('GET', feedPath(filters, asOf, pageParam), undefined, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    // Videos that got clips in the meantime move down.
    refetchOnMount: filters.view === 'mine' ? 'always' : true,
    // Long enough to watch a video and come back to the same place in the list.
    gcTime: 60 * 60_000,
  })

/** `new_count` only counts videos that these filters would show. */
export const useFeedStatus = (filters: FeedFilters, since: string) =>
  useQuery({
    queryKey: [...STATUS, filters, since],
    queryFn: () => {
      const query = queryOf(
        { ...filters, view: filters.view === 'mine' ? 'mine' : undefined },
        { since },
      )
      return request<FeedStatus>('GET', `/api/discover/status?${query}`)
    },
    placeholderData: (previous) => previous && { ...previous, new_count: 0 },
    refetchInterval: (query) => (query.state.data?.syncing ? 2_000 : 30_000),
  })

export function useSync() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: () => request<void>('POST', '/api/discover/sync'),
    onSettled: () => {
      void queries.invalidateQueries({ queryKey: STATUS })
      void queries.invalidateQueries({ queryKey: QUOTA })
    },
  })
}

export const useVideo = (id: string) =>
  useQuery({
    queryKey: [...VIDEO, id],
    queryFn: () =>
      request<VideoDetails>('GET', `/api/discover/videos/${encodeURIComponent(id)}`),
    // A refetch signs the player address again, which reloads the player. Once a day
    // is needed: YouTube data may not stay in view for longer than 30 days.
    staleTime: Infinity,
    refetchInterval: 24 * 3_600_000,
    refetchIntervalInBackground: true,
  })

export const useFeedSources = () =>
  useQuery({
    queryKey: SOURCES,
    queryFn: () => request<FeedSource[]>('GET', '/api/discover/sources'),
  })

export const useQuota = () =>
  useQuery({ queryKey: QUOTA, queryFn: () => request<Quota>('GET', '/api/discover/quota') })

/** Categories and countries come from YouTube, so they need a key. */
export const useCategories = (region: string, enabled: boolean) =>
  useQuery({
    queryKey: ['discover', 'categories', region],
    queryFn: () =>
      request<{ id: string; title: string }[]>(
        'GET',
        `/api/discover/categories?region=${encodeURIComponent(region)}`,
      ),
    staleTime: Infinity,
    enabled,
  })

export const useRegions = (enabled: boolean) =>
  useQuery({
    queryKey: ['discover', 'regions'],
    queryFn: () => request<string[]>('GET', '/api/discover/regions'),
    staleTime: Infinity,
    enabled,
  })

export const useHiddenChannels = () =>
  useQuery({
    queryKey: HIDDEN_CHANNELS,
    queryFn: () => request<HiddenChannel[]>('GET', '/api/discover/hidden-channels'),
  })

type FeedData = InfiniteData<FeedPage>

/** Change videos that are already on screen, without fetching the list again. */
function patchVideos(queries: QueryClient, ids: ReadonlySet<string>, patch: Partial<FeedVideo>) {
  queries.setQueriesData<FeedData>({ queryKey: FEED }, (data) =>
    data
      ? {
          ...data,
          pages: data.pages.map((page) => ({
            ...page,
            items: page.items.map((video) =>
              ids.has(video.video_id) ? { ...video, ...patch } : video,
            ),
          })),
        }
      : data,
  )
  for (const id of ids) {
    queries.setQueryData<VideoDetails>([...VIDEO, id], (video) => video && { ...video, ...patch })
  }
}

/** Lists that are not on screen pick up the change when the user opens them. */
const refreshOtherLists = (queries: QueryClient) =>
  queries.invalidateQueries({ queryKey: FEED, type: 'inactive', refetchType: 'none' })

export function useMark() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: ({ video, mark }: { video: FeedVideo; mark: Mark }) =>
      request<void>('PUT', `/api/discover/videos/${encodeURIComponent(video.video_id)}/mark`, {
        state: mark,
      }),
    onMutate: ({ video, mark }) => patchVideos(queries, new Set([video.video_id]), { mark }),
    onError: (_error, { video }) =>
      patchVideos(queries, new Set([video.video_id]), { mark: video.mark }),
    onSuccess: () => refreshOtherLists(queries),
  })
}

export const sendSeen = (ids: string[]) =>
  request<void>('POST', '/api/discover/seen', { video_ids: ids })

/** Take the "New" label off. Called when the user leaves the list, not while reading. */
export const clearNew = (queries: QueryClient, ids: ReadonlySet<string>) =>
  patchVideos(queries, ids, { is_new: false })

export function useHideChannel() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: ({ channel, hidden }: { channel: HiddenChannel; hidden: boolean }) =>
      request<void>(
        hidden ? 'PUT' : 'DELETE',
        `/api/discover/hidden-channels/${encodeURIComponent(channel.channel_id)}`,
      ),
    onMutate: ({ channel, hidden }) => {
      queries.setQueryData<HiddenChannel[]>(HIDDEN_CHANNELS, (channels = []) => {
        const others = channels.filter((other) => other.channel_id !== channel.channel_id)
        return hidden ? [...others, channel] : others
      })
    },
    onSettled: () => {
      void queries.invalidateQueries({ queryKey: HIDDEN_CHANNELS })
      void refreshOtherLists(queries)
    },
  })
}

function useSourceMutation<Input, Output>(mutationFn: (input: Input) => Promise<Output>) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: () => {
      for (const queryKey of [SOURCES, QUOTA, STATUS, FEED]) void queries.invalidateQueries({ queryKey })
    },
  })
}

export const useAddSource = () =>
  useSourceMutation((source: NewFeedSource) =>
    request<FeedSource>('POST', '/api/discover/sources', source),
  )

export const useUpdateSource = () =>
  useSourceMutation(({ id, ...patch }: FeedSourcePatch & { id: string }) =>
    request<FeedSource>('PATCH', `/api/discover/sources/${encodeURIComponent(id)}`, patch),
  )

export const useDeleteSource = () =>
  useSourceMutation((id: string) =>
    request<void>('DELETE', `/api/discover/sources/${encodeURIComponent(id)}`),
  )

/** For settings that shape the feed. With `sync` the lists are fetched again as well. */
export async function refreshDiscover(queries: QueryClient, { sync }: { sync: boolean }) {
  // A sync that cannot start is explained in Discover itself.
  if (sync) await request<void>('POST', '/api/discover/sync').catch(() => undefined)
  await queries.invalidateQueries({ queryKey: DISCOVER })
}

export function useDeleteFeedData() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: () => request<void>('DELETE', '/api/discover/data'),
    onSuccess: () => {
      for (const queryKey of [FEED, VIDEO]) queries.removeQueries({ queryKey })
      return queries.invalidateQueries({ queryKey: DISCOVER })
    },
  })
}

export interface KeyTest {
  ok: boolean
  /** `ok`, or an error code. */
  code: string
}
const KEY_TEST = ['youtube-key-test']
const testKey = () => request<KeyTest>('POST', '/api/discover/test-key')

/** The last test of the YouTube key in this window. It only runs when asked. */
export const useYoutubeKeyTest = () =>
  useQuery({ queryKey: KEY_TEST, queryFn: testKey, enabled: false, retry: false, gcTime: Infinity })

/** Test a key right after saving it. Without a key only the old answer goes. */
export async function checkYoutubeKey(queries: QueryClient, present: boolean) {
  await queries.cancelQueries({ queryKey: KEY_TEST })
  await queries.resetQueries({ queryKey: KEY_TEST })
  if (present) await queries.prefetchQuery({ queryKey: KEY_TEST, queryFn: testKey, retry: false, gcTime: Infinity })
}
