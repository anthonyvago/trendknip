import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request, requestBlob } from './client'
import type { CreateLanguage, Creation } from './create'

/** Where a voice comes from. Other voices on the computer itself can join. */
export type VoiceSourceId = 'system'

export interface Voice {
  id: string
  source: VoiceSourceId
  name: string
  /** Short, in English, from its maker. */
  description: string
  language: CreateLanguage
  gender: 'f' | 'm' | ''
  age: '' | 'young' | 'middle' | 'old'
  accent: string
  /** English words, such as warm or lively. */
  styles: string[]
  sample_url: string
}

export interface VoiceList {
  voices: Voice[]
  /** How many there are without the limit. */
  total: number
  sources: {
    id: VoiceSourceId
    ready: boolean
    error_code: string | null
    count: number
  }[]
}

export const VOICES = ['create', 'voices']

/** The best voices for a language, as many as the user wants to choose from. */
export const useVoices = (
  language: CreateLanguage,
  limit: number,
  filter: { search?: string; gender?: string; tone?: string } = {},
) =>
  useQuery({
    queryKey: [...VOICES, language, limit, filter],
    queryFn: () => {
      const query = new URLSearchParams({ language, limit: String(limit) })
      for (const [name, value] of Object.entries(filter)) if (value) query.set(name, value)
      return request<VoiceList>('GET', `/api/create/voices?${query}`)
    },
    placeholderData: (previous, query) => (query?.queryKey[2] === language ? previous : undefined),
    staleTime: 5 * 60_000,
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

/** Speak a story that is there in another voice, or go back to the one before. */
export function useSpeak(creationId: string, videoId: string) {
  const queries = useQueryClient()
  const path = `/api/create/${creationId}/videos/${videoId}/speak`
  const onSettled = () => queries.invalidateQueries({ queryKey: ['create'] })
  return {
    speak: useMutation({
      /** `all`: for every video of the prompt. */
      mutationFn: (wish: { voice: { id: string; speed: number }; all: boolean }) =>
        request<Creation>('POST', path, wish),
      onSettled,
    }),
    undo: useMutation({
      mutationFn: () => request<Creation>('POST', `${path}/undo`),
      onSettled,
    }),
  }
}

/** The first sentence of the user's own story. */
export async function firstSentence(creationId: string, videoId: string, voiceId: string) {
  const path = `/api/create/${creationId}/videos/${videoId}/sample`
  return URL.createObjectURL(await requestBlob('POST', path, { voice_id: voiceId }))
}
