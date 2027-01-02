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
  /**
   * `coming` is being downloaded, `queued` is next, and `retrying` waits for the internet.
   * `away` only comes when the user asks: they deleted it, or the app may not get it by itself.
   */
  state: 'ready' | 'coming' | 'queued' | 'retrying' | 'no_space' | 'away'
  /** From 0 to 1. */
  progress: number
  /** With `no_space`. */
  needed_bytes: number | null
  free_bytes: number | null
  /** Its licence has rules, which the user has to accept before the first use. */
  needs_terms: boolean
  accepted: boolean
}

export interface VoiceSets {
  /** The app gets them by itself. */
  automatic: boolean
  sets: VoiceSet[]
}

/** Every voice for a language, the natural ones first. */
export const useVoices = (language: CreateLanguage) =>
  useQuery({
    queryKey: ['create', 'voices', language],
    queryFn: () => request<Voice[]>('GET', `/api/create/voices?language=${language}`),
    staleTime: 60_000,
  })

export const VOICE_SETS = ['voice-sets']
const PATH = '/api/create/voice-sets'

export const useSets = () =>
  useQuery({
    queryKey: VOICE_SETS,
    queryFn: () => request<VoiceSets>('GET', PATH),
    refetchInterval: (query) =>
      query.state.data?.sets.some(({ state }) => state !== 'ready' && state !== 'away')
        ? 2000
        : 30_000,
  })

function useSetAction(path: string) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (ids: VoiceSetId[]) => request<VoiceSets>('POST', path, { ids }),
    onSuccess: (sets) => {
      queries.setQueryData(VOICE_SETS, sets)
      void queries.invalidateQueries({ queryKey: ['models'] })
    },
  })
}
/** The user wants these sets, also when they deleted them before. */
export const useDownloadSets = () => useSetAction(PATH)
/** One that is on its way goes before the others. */
export const usePutSetFirst = () => useSetAction(`${PATH}/first`)
/** The user saw the rules of these sets and agrees. */
export const useAcceptTerms = () => useSetAction(`${PATH}/terms`)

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
        accept_terms: boolean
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
