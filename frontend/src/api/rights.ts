import { useQuery } from '@tanstack/react-query'

import { request } from './client'
import type { Contribution, Job, Rights, Source } from './projects'

/** What a user can choose. */
export type Basis = Exclude<Rights['basis'], 'made'>

export interface ImportEstimate {
  /** Null when the website does not say. */
  duration_s: number | null
  estimated_bytes: number | null
  free_bytes: number
  needs_confirmation: boolean
}

export interface RightsChoice {
  basis: Basis
  note?: string
  attribution?: string
  contribution?: Contribution[]
}

const videoPath = (id: string) => `/api/discover/videos/${encodeURIComponent(id)}`

export const saveRights = (sourceId: string, choice: RightsChoice) =>
  request<Source>('PUT', `/api/sources/${sourceId}/rights`, choice)

/** Make a source of a video from the feed, or use the one it already has. */
export const createVideoSource = (videoId: string, choice: RightsChoice) =>
  request<Source>('POST', `${videoPath(videoId)}/source`, choice)

/** What a download would take. Calculated on this computer, nothing is fetched yet. */
export const useVideoEstimate = (videoId: string, enabled: boolean) =>
  useQuery({
    queryKey: ['import-estimate', 'video', videoId],
    queryFn: () => request<ImportEstimate>('GET', `${videoPath(videoId)}/import-estimate`),
    enabled,
  })

export const useSourceEstimate = (sourceId: string, enabled: boolean) =>
  useQuery({
    queryKey: ['import-estimate', 'source', sourceId],
    queryFn: () => request<ImportEstimate>('GET', `/api/sources/${sourceId}/import-estimate`),
    enabled,
  })

/** The newest project the user already made of a video. */
export const useVideoProject = (videoId: string) =>
  useQuery({
    queryKey: ['jobs'],
    queryFn: () => request<Job[]>('GET', '/api/jobs'),
    select: (jobs) => jobs.find(({ source }) => source?.video_id === videoId) ?? null,
  })
