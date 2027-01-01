import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { mediaUrl, request, requestBlob } from './client'
import type { CreateLanguage, Creation } from './create'

export type VoiceSourceId = 'system' | 'elevenlabs' | 'gemini'

export interface Voice {
  id: string
  source: VoiceSourceId
  name: string
  /** Short, in English, from the service. */
  description: string
  language: CreateLanguage
  gender: 'f' | 'm' | ''
  age: '' | 'young' | 'middle' | 'old'
  accent: string
  /** English words, such as warm or lively. */
  styles: string[]
  paid: boolean
  /** US dollars, about. */
  price_per_1000: number | null
  /** Free to play. */
  sample_url: string | null
  /** Without a free sample: what making one costs, in US dollars, about. It is paid once. */
  sample_cost: number | null
}

export interface VoiceList {
  voices: Voice[]
  /** How many there are without the limit. */
  total: number
  sources: {
    id: VoiceSourceId
    ready: boolean
    error_code: string | null
    needs_key: boolean
    costs: boolean
    count: number
    /** With `free`, voices of ElevenLabs are not for videos that earn money. */
    plan: 'free' | 'paid' | ''
  }[]
}

export const VOICES = ['create', 'voices']

/** The best voices for a language, as many as the user wants to choose from. */
export const useVoices = (
  language: CreateLanguage,
  limit: number,
  filter: { search?: string; gender?: string } = {},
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

/** Make a sample that costs money. The user pressed a button that names the costs. */
export function useMakeSample() {
  const queries = useQueryClient()
  return async ({ id, language }: Voice) => {
    const { sample_url } = await request<{ sample_url: string }>(
      'POST',
      '/api/create/voices/sample',
      { voice_id: id, language, accepted: true },
    )
    // From now on it is free.
    void queries.invalidateQueries({ queryKey: VOICES })
    return mediaUrl(sample_url)
  }
}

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

/** The first sentence of the user's own story. Only for voices that are free. */
export async function firstSentence(creationId: string, videoId: string, voiceId: string) {
  const path = `/api/create/${creationId}/videos/${videoId}/sample`
  return URL.createObjectURL(await requestBlob('POST', path, { voice_id: voiceId }))
}
