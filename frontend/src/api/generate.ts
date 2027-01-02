import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'
import type { JobStatus } from './projects'
import type { Ratio } from './settings'

/** See docs/API.md. */
export type GenerationStage = 'thinking' | 'sending' | 'waiting' | 'working' | 'silent' | 'fetching'
export type Quality = 'draft' | 'full'

export interface Generation {
  id: string
  style_id: string
  prompt: string
  ratio: Ratio
  seconds: number
  quality: Quality
  status: JobStatus
  /** Only for the one that is being made now. */
  stage: GenerationStage | null
  error_code: string | null
  created_at: string
  /** When the other computer began. */
  started_at: string | null
  finished_at: string | null
  /** The project, once it is done. */
  job_id: string | null
  thumbnail_url: string | null
}

export interface VideoStyle {
  id: string
  fixed: boolean
  /** Null for a fixed style: those names are in the translations. */
  name: string | null
  idea: string | null
  /** What the model is told. Empty as long as the AI still has to answer. */
  look: string
  written_by: 'ai' | 'user' | 'failed' | null
  /** Made by the user's own model. */
  pictures: string[]
  /** Pictures that are being made, or that failed. */
  work: Generation | null
}

export interface VideoWishes {
  style_id: string
  prompt: string
  ratio: Ratio
  seconds: number
  quality: Quality
}

export interface ComfyTest {
  ok: boolean
  code: string
  version: string | null
  device: string | null
  missing: string[]
}

/** The `provider` of a project and a clip that were made from a text. */
export const GENERATED = 'generated'

export const isMaking = ({ status }: Pick<Generation, 'status'>) =>
  status === 'queued' || status === 'running'

const KEY = ['generate']
const STYLES = [...KEY, 'styles']
const INTERVAL_MS = 1500

export const useGenerations = () =>
  useQuery({
    queryKey: [...KEY, 'videos'],
    queryFn: () => request<Generation[]>('GET', '/api/generate'),
    refetchInterval: (query) => (query.state.data?.some(isMaking) ? INTERVAL_MS : false),
  })

export const useVideoStyles = () =>
  useQuery({
    queryKey: STYLES,
    queryFn: () => request<VideoStyle[]>('GET', '/api/generate/styles'),
    refetchInterval: (query) =>
      query.state.data?.some(({ work }) => work && isMaking(work)) ? INTERVAL_MS : false,
  })

function useGenerateMutation<Input, Output>(run: (input: Input) => Promise<Output>) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: run,
    // Also after a refusal: then it has changed in the meantime.
    onSettled: () => queries.invalidateQueries({ queryKey: KEY }),
  })
}

export const useCreateVideo = () =>
  useGenerateMutation((wishes: VideoWishes) => request<Generation>('POST', '/api/generate', wishes))

export const useCancelGeneration = () =>
  useGenerateMutation((id: string) => request<void>('POST', `/api/generate/${id}/cancel`))

export const useRetryGeneration = () =>
  useGenerateMutation((id: string) => request<void>('POST', `/api/generate/${id}/retry`))

export const useRemoveGeneration = () =>
  useGenerateMutation((id: string) => request<void>('DELETE', `/api/generate/${id}`))

export const useCreateStyle = () =>
  useGenerateMutation((wishes: { idea: string; use_ai: boolean }) =>
    request<VideoStyle>('POST', '/api/generate/styles', wishes),
  )

export const useChangeStyle = () =>
  useGenerateMutation(({ id, ...changes }: { id: string; name: string; look: string }) =>
    request<VideoStyle>('PATCH', `/api/generate/styles/${id}`, changes),
  )

export const useDeleteStyle = () =>
  useGenerateMutation((id: string) => request<void>('DELETE', `/api/generate/styles/${id}`))

export const useMakePictures = () =>
  useGenerateMutation((id: string) =>
    request<VideoStyle>('POST', `/api/generate/styles/${id}/pictures`),
  )

export const useRemovePictures = () =>
  useGenerateMutation((id: string) => request<void>('DELETE', `/api/generate/styles/${id}/pictures`))

export const testComfy = () => request<ComfyTest>('POST', '/api/generate/test')
