import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { ApiError, follow, request } from './client'
import { useSettings, type ProviderName } from './settings'

export interface AiModel {
  id: string
  name: string
}

export interface AiProvider {
  name: ProviderName
  requires_key: boolean
  has_key: boolean
  available: boolean
  detail_code:
    | 'ok'
    | 'no_key'
    | 'bad_key'
    | 'unreachable'
    | 'no_models'
    | 'rate_limited'
    | 'error'
    /** Another program answers at the address of Ollama. */
    | 'not_ollama'
    /** Ollama is there, but only without https. */
    | 'http_only'
  models: AiModel[]
}

const KEY = ['ai', 'providers']

/** Whether a provider can be used, and with which models. This can take a few seconds. */
export function useAiProvider(name: ProviderName) {
  const address = useSettings().data?.providers[name]?.base_url
  return useQuery({
    queryKey: [...KEY, name, address],
    queryFn: () => request<AiProvider>('GET', `/api/ai/providers/${name}`),
    enabled: name !== 'quick',
    // Somebody can have turned the computer on in the meantime.
    staleTime: 0,
    retry: false,
  })
}

/** Ask again, for example after a new key. */
export function useRefreshAiProviders() {
  const queries = useQueryClient()
  return () => queries.invalidateQueries({ queryKey: KEY })
}

/** Download a model with Ollama. Leaving the screen stops the download. */
export function useOllamaPull() {
  const refresh = useRefreshAiProviders()
  const [progress, setProgress] = useState<number | null>(null)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])

  const pull = useMutation({
    mutationFn: async (model: string) => {
      const abort = new AbortController()
      controller.current = abort
      setProgress(null)
      let finished = false
      let failure: string | null = null
      try {
        await follow(
          '/api/ai/ollama/pull',
          ({ event, data }) => {
            if (event === 'progress') {
              const { completed, total } = data as { completed?: number; total?: number }
              setProgress(completed && total ? completed / total : null)
            } else if (event === 'done') {
              finished = true
            } else if (event === 'failed') {
              failure = (data as { error_code?: string }).error_code ?? 'unknown'
            }
          },
          abort.signal,
          { model },
        )
      } catch (error) {
        if (abort.signal.aborted) return false
        throw error instanceof ApiError ? error : new ApiError(0, 'backend_unreachable', String(error))
      }
      if (!finished) throw new ApiError(0, failure ?? 'unknown', 'The download did not finish.')
      await refresh()
      return true
    },
  })

  return { pull, progress, stop: () => controller.current?.abort() }
}
