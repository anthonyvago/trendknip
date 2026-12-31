import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, follow, request, type StreamEvent } from './client'

/** See docs/API.md. */
export interface Rights {
  /** `made`: by TrendKnip, which nobody chooses. */
  basis: 'own' | 'permission' | 'creative_commons' | 'made'
  note: string
  attribution: string
  confirmed_at: string
  /** What the user adds to a video of someone else. Null: did not say. Empty: nothing yet. */
  contribution: Contribution[] | null
}
export type Contribution = 'voice' | 'intro' | 'own_material'

export interface Source {
  id: string
  type: 'upload' | 'youtube' | 'link' | 'made'
  title: string
  url: string | null
  video_id: string | null
  filename: string | null
  channel: string | null
  duration_s: number
  width: number | null
  height: number | null
  fps: number | null
  has_audio: boolean
  has_video: boolean
  file_state: 'present' | 'pending' | 'removed'
  size_bytes: number
  created_at: string
  rights: Rights | null
}

export type JobStatus = 'queued' | 'running' | 'failed' | 'done' | 'cancelled'
export type Stage = 'download' | 'prepare' | 'transcribe' | 'highlights' | 'captions'

export interface Job {
  id: string
  source_id: string
  status: JobStatus
  /** While the job is queued: the step it waits for. */
  current_stage: Stage | ''
  /** The website refused another video. The next attempt is at this time. */
  paused_until: string | null
  /** The user put this job before the others. */
  is_first: boolean
  /** While it waits: its place among those that want the same, and the job that is busy there. */
  place: number | null
  waits_for: string | null
  progress: number
  error_code: string | null
  error: string | null
  /** With `disk_full`. */
  needed_bytes: number | null
  free_bytes: number | null
  provider: string
  created_at: string
  updated_at: string
  started_at: string | null
  finished_at: string | null
  clip_count: number
  /** Clips whose framing is ready, while the app still works on the rest in the background. */
  framing: { done: number; total: number } | null
  /** Clips that are ready to publish: approved, or exported already. */
  approved_count: number
  thumbnail_url: string | null
  source: Source | null
}

/** What the `progress` event reports. All progress is 0..1. */
export interface JobProgress {
  stage: Stage
  stage_progress: number
  overall: number
  /** What the stage is doing, when that takes long for another reason. */
  detail?: 'model_download' | 'thinking' | null
  /** For this step. Null while nobody can tell. */
  seconds_left?: number | null
  thinking?: Thinking | null
}

/** What an AI is busy with. */
export interface Thinking {
  part: number
  parts: number
  /** How long it has been busy with this part. */
  seconds: number
  model: string
  server: string
}

export const isActive = (job: Pick<Job, 'status'>) =>
  job.status === 'queued' || job.status === 'running'

export const VIDEO_EXTENSIONS = ['mp4', 'mov', 'mkv', 'webm', 'm4v', 'mp3', 'wav', 'm4a']

const SOURCES = ['sources']
const JOBS = ['jobs']

/**
 * The list polls. A stream of events per running job would use up the connections a
 * browser allows to one address, and then nothing else gets through.
 */
const LIST_INTERVAL_MS = 1500

export const useSources = () =>
  useQuery({ queryKey: SOURCES, queryFn: () => request<Source[]>('GET', '/api/sources') })

export const useJobs = () =>
  useQuery({
    queryKey: JOBS,
    queryFn: () => request<Job[]>('GET', '/api/jobs'),
    refetchInterval: (query) =>
      query.state.data?.some((job) => isActive(job) || job.framing) ? LIST_INTERVAL_MS : false,
  })

export const useJob = (id: string) =>
  useQuery({
    queryKey: [...JOBS, id],
    queryFn: () => request<Job>('GET', `/api/jobs/${id}`),
    refetchInterval: (query) =>
      query.state.data && isActive(query.state.data) ? LIST_INTERVAL_MS : false,
  })

export const importSource = (path: string, options: { importId?: string; again: boolean }) =>
  request<Source>('POST', '/api/sources/import', {
    path,
    import_id: options.importId,
    again: options.again,
  })

/** How far a running import is, or null when it has not started or has ended. */
export const importProgress = async (importId: string) =>
  (await request<{ progress: number | null }>('GET', `/api/sources/importing/${importId}`)).progress

export const cancelImport = (importId: string) =>
  request<void>('DELETE', `/api/sources/importing/${importId}`)

export const deleteSource = (id: string) => request<void>('DELETE', `/api/sources/${id}`)

export function uploadSource(file: File, again: boolean, signal?: AbortSignal) {
  const form = new FormData()
  form.append('file', file)
  return request<Source>('POST', `/api/sources/upload?again=${again}`, form, signal)
}

export const attachSubtitles = (sourceId: string, path: string) =>
  request<unknown>('POST', `/api/sources/${sourceId}/subtitles`, { path })

export const attachFile = (sourceId: string, path: string) =>
  request<Source>('POST', `/api/sources/${sourceId}/file`, { path })

export const startJob = (sourceId: string, confirmLarge = false, withoutAi = false) =>
  request<Job>('POST', '/api/jobs', {
    source_id: sourceId,
    confirm_large: confirmLarge,
    without_ai: withoutAi || undefined,
  })

export const retryJob = (id: string) => request<Job>('POST', `/api/jobs/${id}/retry`)

export function useRefreshProjects() {
  const queries = useQueryClient()
  return () =>
    Promise.all([
      queries.invalidateQueries({ queryKey: SOURCES }),
      queries.invalidateQueries({ queryKey: JOBS }),
    ])
}

function useProjectMutation<Input, Output>(run: (input: Input) => Promise<Output>) {
  const refresh = useRefreshProjects()
  return useMutation({ mutationFn: run, onSuccess: refresh })
}

export const useDeleteSource = () =>
  useProjectMutation(deleteSource)

export const usePutFirst = () =>
  useProjectMutation((id: string) => request<Job>('POST', `/api/jobs/${id}/first`))

export const useRetryJob = () => useProjectMutation(retryJob)

export const useCancelJob = () =>
  useProjectMutation((id: string) => request<Job>('POST', `/api/jobs/${id}/cancel`))

const FINAL_EVENTS = ['done', 'failed', 'cancelled']
const RECONNECT_MS = [500, 1000, 2000, 5000]

const pause = (ms: number, signal: AbortSignal) =>
  new Promise<void>((resolve) => {
    const timer = setTimeout(resolve, ms)
    signal.addEventListener('abort', () => (clearTimeout(timer), resolve()), { once: true })
  })

function isFinal({ event, data }: StreamEvent): boolean {
  if (FINAL_EVENTS.includes(event)) return true
  return event === 'snapshot' && !isActive(data as Job)
}

/** Follow a job until it ends, connecting again when the connection drops. */
export async function followJob(
  id: string,
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  let failures = 0
  let finished = false
  while (!signal.aborted && !finished) {
    try {
      await follow(
        `/api/jobs/${id}/events`,
        (event) => {
          failures = 0
          finished ||= isFinal(event)
          onEvent(event)
        },
        signal,
      )
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return
    }
    if (finished) return
    await pause(RECONNECT_MS[Math.min(failures++, RECONNECT_MS.length - 1)]!, signal)
  }
}
