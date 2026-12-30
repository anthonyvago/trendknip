import { useQuery } from '@tanstack/react-query'

import { ApiError, request } from './client'
import { getHealth } from './system'

/** See docs/API.md. */
export interface YtdlpUpdate {
  active: string
  bundled: string
  latest: string | null
  previous: string | null
  state: 'idle' | 'checking' | 'installing' | 'testing'
  error_code: string | null
  checked_at: string | null
}
export interface SpeechModel {
  id: string
  kind: 'speech' | 'face'
  size_bytes: number
  installed: boolean
  recommended: boolean
  download: { progress: number; error_code: string | null } | null
}

export const YTDLP = ['updates']
export const MODELS = ['models']

/** How often to ask again while something is moving. */
const POLL_MS = 1000

export const getUpdates = () => request<{ ytdlp: YtdlpUpdate }>('GET', '/api/updates')
export const getModels = () => request<SpeechModel[]>('GET', '/api/models')

const isDownloading = ({ download }: SpeechModel) => download !== null && !download.error_code

export const useYtdlp = (enabled: boolean) =>
  useQuery({
    queryKey: YTDLP,
    queryFn: getUpdates,
    enabled,
    select: ({ ytdlp }) => ytdlp,
    refetchInterval: ({ state }) =>
      state.data && state.data.ytdlp.state !== 'idle' ? POLL_MS : false,
  })

export const useModels = () =>
  useQuery({
    queryKey: MODELS,
    queryFn: getModels,
    refetchInterval: ({ state }) => (state.data?.some(isDownloading) ? POLL_MS : false),
  })

export const runYtdlp = (action: 'check' | 'update' | 'rollback') =>
  request<unknown>('POST', '/api/updates/ytdlp', { action })

/**
 * True while an analysis, export, or download runs. Replacing the app would end it
 * (SPECIFICATION.md, chapter 11).
 */
export async function isWorking(): Promise<boolean> {
  try {
    const [health, exports, models, updates] = await Promise.all([
      getHealth(),
      request<{ status: string }[]>('GET', '/api/exports/tasks'),
      getModels(),
      getUpdates(),
    ])
    return (
      health.running_job !== null ||
      health.queued > 0 ||
      exports.some(({ status }) => status === 'queued' || status === 'running') ||
      models.some(isDownloading) ||
      ['installing', 'testing'].includes(updates.ytdlp.state)
    )
  } catch (error) {
    // No backend means that nothing runs, and an update may be what repairs it.
    if (error instanceof ApiError && error.code === 'backend_unreachable') return false
    throw error
  }
}
