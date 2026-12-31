import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { mediaUrl, request } from './client'

/** See "Your own voice" in docs/API.md. */
export interface VoicePart {
  recording: string
  /** An introduction comes before the clip, a comment over it. */
  place: 'before' | 'over'
  duration_s: number
  /** For a comment: where it starts, in the time of the source. */
  at_s: number
  word_edits: Record<string, string>
}

export interface Voice {
  parts: VoicePart[]
  /** What the user wants to read out. Null shows the suggestion of the analysis. */
  script: string | null
}

export interface Recording {
  id: string
  duration_s: number
  words: { text: string; start: number; end: number }[]
  /** Why there are no words. */
  words_error: string | null
  url: string
}

const key = (jobId: string) => ['voice', jobId]

/** Every recording of a project, by its id. */
export const useRecordings = (jobId: string) =>
  useQuery({
    queryKey: key(jobId),
    queryFn: async () => {
      const found = await request<Recording[]>('GET', `/api/jobs/${jobId}/voice`)
      return new Map(found.map((item) => [item.id, { ...item, url: mediaUrl(item.url) }]))
    },
    // Before the signatures expire.
    staleTime: 60 * 60 * 1000,
  })

/** Keep a sound: a file the user chose, or what was recorded. Takes as long as writing it down. */
export function useAddRecording(jobId: string) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (sound: string | Blob) => {
      if (typeof sound === 'string') {
        return request<Recording>('POST', `/api/jobs/${jobId}/voice`, {
          path: sound,
        })
      }
      const form = new FormData()
      form.append('file', sound, 'recording')
      return request<Recording>('POST', `/api/jobs/${jobId}/voice/upload`, form)
    },
    onSuccess: () => queries.invalidateQueries({ queryKey: key(jobId) }),
  })
}

export function useWriteDownAgain(jobId: string) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      request<Recording>('POST', `/api/jobs/${jobId}/voice/${id}/transcribe`),
    onSuccess: () => queries.invalidateQueries({ queryKey: key(jobId) }),
  })
}
