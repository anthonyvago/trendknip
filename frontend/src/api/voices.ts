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
  /** Made from a description of the user. */
  made?: boolean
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

/** What a voice is described for: a prompt that is being typed, or a video that is there. */
export interface VoiceFor {
  prompt?: string
  creation_id?: string
  video_id?: string
}

export type Designer = 'elevenlabs' | 'gemini'

export interface VoiceDesign {
  /** A description that fits, to change. */
  description: string
  /** What the previews say. */
  text: string
  services: {
    id: Designer
    ready: boolean
    error_code: string | null
    previews: number
    /** US dollars for one time, about. */
    cost: number
    /** False: the service names no price. */
    knows_price: boolean
    says_text: boolean
    plan: 'free' | 'paid' | ''
    places: { used: number; total: number } | null
  }[]
}

export interface VoicePreview {
  id: string
  sample_url: string
}

export interface MadeVoice {
  id: string
  voice: Voice
  created_at: string
}

/** What the field for describing a voice starts with. Costs nothing. */
export const useVoiceDesign = (language: CreateLanguage, about: VoiceFor) =>
  useQuery({
    queryKey: [...VOICES, 'design', language, about],
    queryFn: () =>
      request<VoiceDesign>('POST', '/api/create/voices/design/start', { language, ...about }),
    staleTime: 60_000,
  })

/** `accepted`: the user pressed a button that names the costs. */
export const makePreviews = (wish: {
  service: Designer
  description: string
  language: CreateLanguage
  text: string
  turn: number
  accepted: boolean
}) => request<VoicePreview[]>('POST', '/api/create/voices/design', wish)

export const useMadeVoices = () =>
  useQuery({
    queryKey: [...VOICES, 'made'],
    queryFn: () => request<MadeVoice[]>('GET', '/api/create/voices/made'),
  })

export function useChangeMadeVoices() {
  const queries = useQueryClient()
  const onSettled = () => queries.invalidateQueries({ queryKey: VOICES })
  return {
    keep: useMutation({
      mutationFn: (wish: { preview_id: string; name: string }) =>
        request<MadeVoice>('POST', '/api/create/voices/made', wish),
      onSettled,
    }),
    rename: useMutation({
      mutationFn: ({ id, name }: { id: string; name: string }) =>
        request<MadeVoice>('PATCH', `/api/create/voices/made/${id}`, { name }),
      onSettled,
    }),
    remove: useMutation({
      mutationFn: (id: string) => request<void>('DELETE', `/api/create/voices/made/${id}`),
      onSettled,
    }),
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
