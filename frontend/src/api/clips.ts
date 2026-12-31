import {
  keepPreviousData,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import { useEffect } from 'react'

import { request } from './client'
import type { PauseStrength, Ratio } from './settings'
import type { Voice } from './voice'

export type { Ratio } from './settings'

/** See docs/API.md. */
export interface Framing {
  mode: 'auto' | 'center' | 'manual' | 'fit'
  x: number
  y: number
}

export type ClipStatus = 'candidate' | 'kept' | 'discarded' | 'exported'

export type OpeningWarning = 'filler' | 'silence' | 'unclear' | 'slow'

export interface Opening {
  text: string
  warnings: OpeningWarning[]
  /** A sentence a little later without any of these. */
  better_start_word: number | null
}

export interface Clip {
  id: string
  job_id: string
  rank: number
  start_s: number
  end_s: number
  /** Of the exported clip, so without the pauses that are cut out. */
  duration_s: number
  start_word: number
  end_word: number
  title: string
  hook: string
  score: number
  reason: string
  status: ClipStatus
  provider: string
  caption_style: string
  caption_position: number | null
  ratio: Ratio
  framing: Framing
  /** Null follows the settings. */
  logo: boolean | null
  title_card: TitleCard
  voice: Voice
  word_edits: Record<string, string>
  /** Which pauses are cut out of the clip. */
  pauses: PauseStrength
  /** Pauses that stay after all, by the index of the word after each. */
  kept_pauses: number[]
  /** Suggestions for viewers, at most 3. Empty for clips of an older version. */
  titles: string[]
  /** A few words to show at the start. May be empty. */
  opening_text: string
  description: string
  /** At most 3, without #. */
  hashtags: string[]
  /** How the clip opens where it starts now. */
  opening: Opening
  /** The last word of the sentence that is the point. */
  payoff_word: number | null
  /** Whether filler words are cut out, and which stay, by the index of the first word. */
  cut_fillers: boolean
  kept_fillers: number[]
  /** Captions in a built-in style keep out of the areas that apps cover. */
  clear_captions: boolean
  exports: Export[]
}

export interface TitleCard {
  show: 'never' | 'start' | 'always'
  /** Null shows the title of the clip. */
  text: string | null
}

export interface TranscriptWord {
  index: number
  text: string
  original: string
  start: number
  end: number
}

/** A part of the video that can be cut out. The breath around it is already left out. */
export interface Pause {
  /** Index of the word after it. */
  word: number
  start_s: number
  end_s: number
  long: boolean
}

/** A filler word that can be cut out, with the silence around it. */
export interface Filler {
  /** Index of its first and last word. */
  word: number
  last_word: number
  text: string
  start_s: number
  end_s: number
}

export interface CropSegment {
  start_s: number
  end_s: number
  width: number
  height: number
  keyframes: { t: number; x: number; y: number }[]
  fit: boolean
  strategy: string
}

export interface CropPath {
  source_width: number
  source_height: number
  segments: CropSegment[]
  /** Why this is not the framing that was asked for. */
  warning: 'faces_unavailable' | 'framing_failed' | null
  /** Between which heights the faces are, as fractions of the frame. */
  faces: [top: number, bottom: number] | null
}

export interface Export {
  id: string
  clip_id: string
  path: string
  filename: string
  exists: boolean
  /** False once the clip looks or sounds different from this file. */
  is_current: boolean
  ratio: Ratio
  style: string
  size_bytes: number
  created_at: string
}

export interface ExportTask {
  id: string
  clip_id: string
  clip_title: string
  job_id: string
  /** Part of sending a post, not started by the user. */
  for_post: boolean
  /** The same for exports that were started together. */
  batch: string | null
  status: 'queued' | 'running' | 'done' | 'failed' | 'cancelled'
  progress: number
  error_code: string | null
  /** With `disk_full`. */
  needed_bytes: number | null
  free_bytes: number | null
  export: Export | null
}

export interface CaptionStyle {
  id: string
  name: string
  builtin: boolean
  font: 'Anton' | 'Inter' | 'Archivo'
  size: number
  primary: string
  accent: string | null
  outline: string
  outline_width: number
  shadow: number
  bold: boolean
  all_caps: boolean
  position: number
  words_per_line: number
  animation: 'none' | 'scale' | 'karaoke'
  scale_percent: number
  box: { color: string; opacity: number } | null
  css_font_scale: number
  /** Free on both sides, as a fraction of the height. Filled in by `clearStyle` only. */
  side_margin?: number
}

/** The fields of a clip the user can change, as `PATCH /clips/{id}` takes them. */
export type ClipEdits = Pick<
  Clip,
  | 'start_word'
  | 'end_word'
  | 'title'
  | 'status'
  | 'caption_style'
  | 'caption_position'
  | 'ratio'
  | 'framing'
  | 'logo'
  | 'title_card'
  | 'voice'
  | 'word_edits'
  | 'pauses'
  | 'kept_pauses'
  | 'cut_fillers'
  | 'kept_fillers'
  | 'clear_captions'
>

/** Seconds of transcript around a clip, so it can be made longer. */
const CONTEXT_S = 30
const TASK_INTERVAL_MS = 700
const MEDIA_INTERVAL_MS = 1000

const TASKS = ['export-tasks']
export const clipsKey = (jobId: string) => ['clips', jobId]

export const isRendering = (task: Pick<ExportTask, 'status'>) =>
  task.status === 'queued' || task.status === 'running'

export const clipsQuery = (jobId: string) =>
  queryOptions({
    queryKey: clipsKey(jobId),
    queryFn: () => request<Clip[]>('GET', `/api/jobs/${jobId}/clips`),
  })

export const useClips = (jobId: string) => useQuery(clipsQuery(jobId))

export const patchClip = (id: string, edits: Partial<ClipEdits>) =>
  request<Clip>('PATCH', `/api/clips/${id}`, edits)

/** Signed address of an exported file, which is what gets published. */
export const useExportMedia = (exportId: string | undefined) =>
  useQuery({
    enabled: exportId !== undefined,
    queryKey: ['export-media', exportId],
    queryFn: () => request<{ video_url: string }>('GET', `/api/exports/${exportId}/media`),
    // Before the signature expires.
    staleTime: 60 * 60 * 1000,
    retry: false,
  })

export interface JobMedia {
  /** `null` while a copy is made that the player can show. */
  video_url: string | null
  progress: number | null
}

export const useJobMedia = (jobId: string, enabled: boolean) =>
  useQuery({
    enabled,
    queryKey: ['media', jobId],
    queryFn: () => request<JobMedia>('GET', `/api/jobs/${jobId}/media`),
    staleTime: Infinity,
    refetchInterval: (query) => (query.state.data?.video_url === null ? MEDIA_INTERVAL_MS : false),
  })

type SavedRange = Pick<Clip, 'id' | 'start_word' | 'end_word' | 'start_s'>

/** `range` must be the saved range: the backend adds context around that. */
export const useClipWords = ({ id, start_word, end_word }: SavedRange) =>
  useQuery({
    queryKey: ['words', id, start_word, end_word],
    queryFn: () =>
      request<TranscriptWord[]>('GET', `/api/clips/${id}/words?context_s=${CONTEXT_S}`),
    staleTime: Infinity,
    placeholderData: (previous, query) => (query?.queryKey[1] === id ? previous : undefined),
  })

/** The whole transcript, for choosing a part by hand. */
export const useJobWords = (jobId: string, enabled = true) =>
  useQuery({
    enabled,
    queryKey: ['words', 'job', jobId],
    queryFn: () => request<TranscriptWord[]>('GET', `/api/jobs/${jobId}/words`),
    staleTime: Infinity,
  })

/** Make a clip of a part the user chose. */
export function useCreateClip(jobId: string) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (range: Pick<Clip, 'start_word' | 'end_word'>) =>
      request<Clip>('POST', `/api/jobs/${jobId}/clips`, range),
    onSuccess: () =>
      Promise.all(
        // The job as well: a search that found nothing counts as finished now.
        [clipsKey(jobId), ['jobs']].map((queryKey) => queries.invalidateQueries({ queryKey })),
      ),
  })
}

/** Every pause in the video, whatever the clip, so trimming needs no new list. */
export const usePauses = (jobId: string) =>
  useQuery({
    queryKey: ['pauses', jobId],
    queryFn: () => request<Pause[]>('GET', `/api/jobs/${jobId}/pauses`),
    staleTime: Infinity,
  })

/** Every filler word in the video that can be cut out. */
export const useFillers = (jobId: string) =>
  useQuery({
    queryKey: ['fillers', jobId],
    queryFn: () => request<Filler[]>('GET', `/api/jobs/${jobId}/fillers`),
    staleTime: Infinity,
  })

export interface PlacedCropPath {
  path: CropPath
  /** The path counts from the start of the clip at the time it was made. */
  startS: number
}

/** The automatic framing. The other modes follow from the clip itself. */
export function useCropPath(
  { id, start_word, end_word, start_s }: SavedRange,
  ratio: Ratio,
  enabled: boolean,
) {
  const queries = useQueryClient()
  // Whoever chooses it anew gets it anew, made by the current version of the app.
  useEffect(() => {
    if (!enabled) queries.removeQueries({ queryKey: ['crop-path', id] })
  }, [enabled, id, queries])
  return useQuery({
    queryKey: ['crop-path', id, ratio, start_word, end_word],
    queryFn: async (): Promise<PlacedCropPath> => ({
      path: await request<CropPath>('GET', `/api/clips/${id}/crop-path`),
      startS: start_s,
    }),
    enabled,
    // With a warning it is worth another try, for example when there is internet again.
    staleTime: (query) => (query.state.data?.path.warning ? 0 : Infinity),
    placeholderData: (previous, query) =>
      query?.queryKey[1] === id && query.queryKey[2] === ratio ? previous : undefined,
  })
}

export const useCaptionStyles = () =>
  useQuery({
    queryKey: ['caption-styles'],
    queryFn: () => request<CaptionStyle[]>('GET', '/api/caption-styles'),
  })

export const useExportTasks = () =>
  useQuery({
    queryKey: TASKS,
    queryFn: () => request<ExportTask[]>('GET', '/api/exports/tasks'),
    refetchInterval: (query) => (query.state.data?.some(isRendering) ? TASK_INTERVAL_MS : false),
    placeholderData: keepPreviousData,
  })

export function useExportClip() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (clipId: string) => request<ExportTask>('POST', `/api/clips/${clipId}/export`),
    onSuccess: () => queries.invalidateQueries({ queryKey: TASKS }),
  })
}

/** Every approved clip of a project that has no matching file yet. */
/** What to show in Finder or Explorer to open the folder for clips. */
export const useExportFolder = () =>
  useMutation({ mutationFn: () => request<{ show: string }>('POST', '/api/exports/folder') })

export function useExportApproved() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (jobId: string) =>
      request<{ tasks: ExportTask[]; skipped: number }>('POST', `/api/jobs/${jobId}/export`),
    onSuccess: () => queries.invalidateQueries({ queryKey: TASKS }),
  })
}

export function useCancelBatch() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (batch: string) => request<unknown>('POST', `/api/exports/batches/${batch}/cancel`),
    onSuccess: () => queries.invalidateQueries({ queryKey: TASKS }),
  })
}

export const isApproved = ({ status }: Clip) => status === 'kept' || status === 'exported'

/** Only the latest export counts, as everywhere in the editor. */
export const hasCurrentFile = ({ exports: [latest] }: Clip) =>
  Boolean(latest?.exists && latest.is_current)

/** Approved, and without a file that shows the clip as it is now. */
export const waitsForExport = (clip: Clip) => isApproved(clip) && !hasCurrentFile(clip)

/** Exports that were started together, the oldest first. */
export function batchesOf(tasks: readonly ExportTask[]) {
  const groups = new Map<string, ExportTask[]>()
  for (const task of tasks) {
    if (task.batch) groups.set(task.batch, [...(groups.get(task.batch) ?? []), task])
  }
  return [...groups].map(([id, own]) => {
    const ended = own.filter((task) => !isRendering(task))
    const progress = own.reduce((sum, task) => sum + (isRendering(task) ? task.progress : 1), 0)
    return {
      id,
      projectId: own[0]!.job_id,
      tasks: own,
      active: ended.length < own.length,
      done: own.filter(({ status }) => status === 'done'),
      failed: own.filter(({ status }) => status === 'failed'),
      /** Which one is being worked on, counted from 1. */
      number: Math.min(ended.length + 1, own.length),
      progress: progress / own.length,
    }
  })
}

export function useCancelExport() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (taskId: string) => request<unknown>('POST', `/api/exports/tasks/${taskId}/cancel`),
    onSuccess: () => queries.invalidateQueries({ queryKey: TASKS }),
  })
}
