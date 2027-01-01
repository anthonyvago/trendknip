import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request, requestBlob } from './client'
import type { CreateLanguage, Creation } from './create'

/** One that the app downloads. The voices of the computer itself are `system`. */
export type VoiceSetId = 'kitten' | 'supertonic' | 'pokka'

export interface Voice {
  id: string
  source: VoiceSetId | 'system'
  name: string
  language: CreateLanguage
  gender: 'f' | 'm' | ''
  accent: string
  /** English words, such as warm or lively. */
  styles: string[]
  sample_url: string
}

export interface VoiceSet {
  id: VoiceSetId
  model_id: string
  size_bytes: number
  installed: boolean
  /** Its licence has rules for everybody who uses it. */
  needs_terms: boolean
}

export interface VoiceList {
  /** Every voice, the natural ones first. */
  voices: Voice[]
  sets: VoiceSet[]
}

const VOICES = ['create', 'voices']

export const useVoices = (language: CreateLanguage) =>
  useQuery({
    queryKey: [...VOICES, language],
    queryFn: () => request<VoiceList>('GET', `/api/create/voices?language=${language}`),
    staleTime: 60_000,
  })

/** The user wants these sets and agrees to their rules, so the download starts. */
export function useDownloadSets() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (ids: VoiceSetId[]) =>
      request<VoiceSet[]>('POST', '/api/create/voice-sets', { ids }),
    onSettled: () =>
      Promise.all(
        [VOICES, ['models']].map((queryKey) => queries.invalidateQueries({ queryKey })),
      ),
  })
}

/** Which voices have read the story of this video. The app does that in the background. */
export const useReadings = (creationId: string, videoId: string) =>
  useQuery({
    queryKey: ['create', 'readings', creationId, videoId],
    queryFn: () =>
      request<{ ready: string[] }>('GET', `/api/create/${creationId}/videos/${videoId}/readings`),
    refetchInterval: 2000,
  })

/** The creation that a project was made from. */
export const useCreationOf = (jobId: string) =>
  useQuery({
    queryKey: ['create', 'of', jobId],
    queryFn: async () =>
      (await request<Creation[]>('GET', `/api/create?job_id=${encodeURIComponent(jobId)}`))[0] ??
      null,
    refetchInterval: (query) => (query.state.data?.status === 'working' ? 1000 : false),
  })

/** Let another voice read the same story, or go back to the one before. */
export function useSpeak(creationId: string, videoId: string) {
  const queries = useQueryClient()
  const path = `/api/create/${creationId}/videos/${videoId}/speak`
  const onSettled = () => queries.invalidateQueries({ queryKey: ['create'] })
  return {
    speak: useMutation({
      /** `all`: for every video of the prompt. */
      mutationFn: (wish: {
        voice: { id: string; speed: number }
        all: boolean
        confirm_download: boolean
      }) => request<Creation>('POST', path, wish),
      onSettled,
    }),
    undo: useMutation({
      mutationFn: () => request<Creation>('POST', `${path}/undo`),
      onSettled,
    }),
  }
}

/** The user's own story: all of it when this voice has read it, otherwise how it begins. */
export async function hearStory(creationId: string, videoId: string, voiceId: string) {
  const path = `/api/create/${creationId}/videos/${videoId}/sample`
  return URL.createObjectURL(await requestBlob('POST', path, { voice_id: voiceId }))
}
