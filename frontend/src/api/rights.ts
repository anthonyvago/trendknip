import { useQuery } from '@tanstack/react-query'

import { request } from './client'

export type Basis = 'own' | 'permission' | 'creative_commons'

/** The parts of a source and a job that this feature needs. See docs/API.md. */
export interface RightsSource {
  id: string
  video_id: string | null
  file_state: 'present' | 'pending' | 'removed'
  rights: { basis: Basis; note: string; attribution: string } | null
}
export interface StartedJob {
  id: string
  error_code: string | null
  source: RightsSource | null
}

export interface ImportEstimate {
  duration_s: number
  estimated_bytes: number
  free_bytes: number
  needs_confirmation: boolean
}

export interface RightsChoice {
  basis: Basis
  note?: string
}

const videoPath = (id: string) => `/api/discover/videos/${encodeURIComponent(id)}`

export const saveRights = (sourceId: string, choice: RightsChoice) =>
  request<RightsSource>('PUT', `/api/sources/${sourceId}/rights`, choice)

/** Make a source of a video from the feed, or use the one it already has. */
export const createVideoSource = (videoId: string, choice: RightsChoice) =>
  request<RightsSource>('POST', `${videoPath(videoId)}/source`, choice)

export const attachFile = (sourceId: string, path: string) =>
  request<RightsSource>('POST', `/api/sources/${sourceId}/file`, { path })

export const startJob = (sourceId: string, confirmLarge = false) =>
  request<StartedJob>('POST', '/api/jobs', { source_id: sourceId, confirm_large: confirmLarge })

export const retryJob = (jobId: string) =>
  request<StartedJob>('POST', `/api/jobs/${jobId}/retry`)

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
    queryFn: () => request<StartedJob[]>('GET', '/api/jobs'),
    select: (jobs) => jobs.find(({ source }) => source?.video_id === videoId) ?? null,
  })
