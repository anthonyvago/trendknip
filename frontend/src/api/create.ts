/** Videos from a prompt. See "Videos from a prompt" in docs/API.md. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'
import type { Character, Look } from './look'
import type { Model } from './models'

export type CreateLanguage = 'en' | 'nl'

export interface Plan {
  subject: string
  count: number
  seconds: number
  language: CreateLanguage
  different: boolean
  tone: '' | 'funny' | 'scary' | 'exciting' | 'sad' | 'calm'
  /** A text in the prompt that is used as it is. */
  story: string | null
  /** What the prompt itself named. The rest is a default. */
  /** Real pictures, or the figures of the app. Empty: the prompt does not say. */
  style: '' | 'realistic' | 'drawn'
  said: ('count' | 'seconds' | 'language')[]
}

/** With how many stories the app has for this prompt without an AI. */
export interface Understood extends Plan {
  stories: number
  /** How long one of those can last at most. Null when an AI writes the stories. */
  longest_s: number | null
  /** What an ad or invitation still needs from the user. */
  missing: ('name' | 'what' | 'when')[]
  /** Sorts the list of voices. */
  voice_tone: string
}

export interface CreationOptions {
  /** `name` is only for showing. */
  voice: { kind: 'computer'; id: string; name?: string; speed: number } | { kind: 'own' }
  /** Sources that may be used, the most wanted first. */
  pictures: string[]
  sound: 'none' | 'soft'
  /** Null: the app chooses, another one for every video. */
  look: Look | null
  /** At most four, the main character first. Empty: the app chooses. */
  characters: Character[]
  /** Ids of what the look was made from. */
  inspirations: string[]
}

export interface Picture {
  source: string
  ref: string
  kind: 'image' | 'video'
  from_s: number
  credit: string
  /** By the user, so it stays when the story changes. */
  chosen: boolean
  /** Made by an AI. */
  synthetic: boolean
  /** On a title card: why there is no real picture. */
  error_code: string
  thumbnail_url: string | null
}

/** Words from the lists in `backend/trendknip/create/shows.py`. */
export interface Shows {
  place: string
  /** At most two. `word` is on a sign. */
  things: { kind: string; colour: string | null; word: string }[]
  /** `one` is the main character. */
  who: 'nobody' | 'one' | 'two' | 'group'
  action: string
  time: 'day' | 'evening' | 'night' | null
  shot: 'wide' | 'close' | 'behind' | 'low' | null
}

export interface Scene {
  id: string
  /** What is said. */
  text: string
  /** What the picture should show, in English. */
  wish: string
  /** Text over the picture, such as the name in an ad. At most two lines. */
  title: string
  /** What the app draws. Null: it follows from the text. */
  shows: Shows | null
  picture: Picture | null
  start_s: number | null
  end_s: number | null
}

export interface Story {
  title: string
  description: string
  hashtags: string[]
  hero: string
  place: string
  /** Gives the point away. */
  ending: string
  /** Tips, facts, or history, which an AI can have wrong. */
  to_check: boolean
  scenes: Scene[]
}

export interface CreationVideo {
  id: string
  /** From 1. */
  position: number
  status: 'waiting' | 'working' | 'needs_voice' | 'done' | 'failed' | 'cancelled'
  step: '' | 'story' | 'voice' | 'pictures' | 'video'
  step_done: number
  /** 0 when it is not known. */
  step_of: number
  /** For its turn, because other work is busy. */
  waits: boolean
  error_code: string | null
  /** The file of the project and the part of this video. */
  preview: { url: string; start_s: number; end_s: number } | null
  /** Who tells the story now. Null: the user. */
  voice: { id: string; name: string; source: string } | null
  /** The voice before this one is still there. */
  can_undo_voice: boolean
  /** What to answer when YouTube asks about altered or synthetic content. */
  disclose: boolean
  /** Changed since it was made. */
  outdated: boolean
  story: Story | null
  clip_id: string | null
}

export interface Cost {
  currency: string
  amount: number
  exact: boolean
  items: {
    source: string
    count: number
    amount: number
    /** Absent in an older answer: pictures. */
    unit?: 'pictures' | 'characters'
  }[]
}

export interface Creation {
  id: string
  prompt: string
  plan: Plan
  options: CreationOptions
  /** `asks` waits for the answer about the costs. */
  status: 'working' | 'asks' | 'done' | 'cancelled'
  cost: Cost | null
  /** The project, from the first finished video on. */
  job_id: string | null
  created_at: string
  videos: CreationVideo[]
}

export interface CreateChoices {
  writer: {
    provider: string
    model: string
    server: string | null
    ready: boolean
    error_code: string | null
    /** The user was not told yet that text goes to this server. */
    notice: boolean
  }
  voices: {
    id: string
    name: string
    language: CreateLanguage
    gender: 'f' | 'm' | ''
    sample_url: string | null
  }[]
  /** To download first. */
  voice_model: Model | null
  pictures: {
    id: string
    ready: boolean
    error_code: string | null
    needs_key: boolean
    costs: boolean
    online: boolean
    /** An AI makes them. */
    synthetic: boolean
  }[]
}

export interface NewCreation {
  prompt: string
  /** What the user changed. The rest is read from the prompt. */
  plan?: Partial<Pick<Plan, 'count' | 'seconds' | 'language'>>
  options?: CreationOptions
  /** Texts of the user, one per video. Then no AI is needed. */
  stories?: string[]
  confirm_download?: boolean
}

export interface StoryChange {
  title?: string
  description?: string
  hashtags?: string[]
  scenes?: { id?: string; text: string; wish: string }[]
}

const CREATIONS = ['create', 'list']
const CHOICES = ['create', 'choices']
const POLL_MS = 1000

export const useCreateChoices = () =>
  useQuery({
    queryKey: CHOICES,
    queryFn: () => request<CreateChoices>('GET', '/api/create/choices'),
  })

export const useRefreshChoices = () => {
  const queries = useQueryClient()
  return () => queries.invalidateQueries({ queryKey: CHOICES })
}

/** How the app understands a prompt. By rules on this computer, so it can follow the typing. */
export const usePlan = (prompt: string) =>
  useQuery({
    queryKey: ['create', 'plan', prompt],
    queryFn: ({ signal }) => request<Understood>('POST', '/api/create/understand', { prompt }, signal),
    enabled: prompt !== '',
    placeholderData: (previous) => previous,
    staleTime: Infinity,
  })

/** The newest creations, newest first. */
export const useCreations = () =>
  useQuery({
    queryKey: CREATIONS,
    queryFn: () => request<Creation[]>('GET', '/api/create'),
    refetchInterval: (query) =>
      query.state.data?.some(({ status }) => status === 'working') ? POLL_MS : false,
  })

function useCreateMutation<Input, Output>(run: (input: Input) => Promise<Output>) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: run,
    onSettled: () =>
      Promise.all(
        [CREATIONS, ['jobs'], ['sources']].map((queryKey) =>
          queries.invalidateQueries({ queryKey }),
        ),
      ),
  })
}

export const useStartCreation = () =>
  useCreateMutation((creation: NewCreation) => request<Creation>('POST', '/api/create', creation))

export type CreationAction = 'cancel' | 'resume' | 'videos'
export const useCreationAction = (id: string) =>
  useCreateMutation((action: CreationAction) =>
    request<Creation>('POST', `/api/create/${id}/${action}`),
  )
export const useDeleteCreation = () =>
  useCreateMutation((id: string) => request<void>('DELETE', `/api/create/${id}`))
export const useAnswerCost = (id: string) =>
  useCreateMutation((accepted: boolean) =>
    request<Creation>('POST', `/api/create/${id}/cost`, { accepted }),
  )

/** Everything that can be done with one video of a creation. */
export function useVideoActions(creationId: string, videoId: string) {
  const path = `/api/create/${creationId}/videos/${videoId}`
  return {
    make: useCreateMutation(() => request<unknown>('POST', `${path}/make`)),
    cancel: useCreateMutation(() => request<unknown>('POST', `${path}/cancel`)),
    rewrite: useCreateMutation((wish: string) =>
      request<unknown>('POST', `${path}/rewrite`, wish ? { wish } : {}),
    ),
    change: useCreateMutation((change: StoryChange) => request<unknown>('PATCH', path, change)),
    /** Another picture for one scene. Without a source the app picks one. */
    picture: useCreateMutation(({ scene, source }: { scene: string; source?: string }) =>
      request<unknown>('POST', `${path}/scenes/${scene}/picture`, source ? { source } : {}),
    ),
    /** The user's own voice: a file on this computer, or what was recorded here. */
    voice: useCreateMutation((sound: string | Blob) => {
      if (typeof sound === 'string') return request<unknown>('POST', `${path}/voice`, { path: sound })
      const form = new FormData()
      form.append('file', sound, 'recording')
      return request<unknown>('POST', `${path}/voice/upload`, form)
    }),
  }
}
