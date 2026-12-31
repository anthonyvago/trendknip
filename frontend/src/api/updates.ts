import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

import { request } from './client'
import { getHealth } from './system'

/** See docs/API.md. */
export interface YtdlpUpdate {
  active: string
  bundled: string
  latest: string | null
  update_available: boolean
  /** The user went back from `latest`, so it only returns when they ask for it. */
  rejected: boolean
  previous: string | null
  state: 'idle' | 'checking' | 'installing' | 'testing'
  error_code: string | null
  checked_at: string | null
}

export const YTDLP = ['updates']

/** How often to ask again while something is moving. */
const POLL_MS = 1000

const getUpdates = () => request<{ ytdlp: YtdlpUpdate }>('GET', '/api/updates')

export const useYtdlp = (enabled: boolean) =>
  useQuery({
    queryKey: YTDLP,
    queryFn: getUpdates,
    enabled,
    select: ({ ytdlp }) => ytdlp,
    refetchInterval: ({ state }) =>
      state.data && state.data.ytdlp.state !== 'idle' ? POLL_MS : false,
  })

export const runYtdlp = (action: 'check' | 'update' | 'rollback') =>
  request<unknown>('POST', '/api/updates/ytdlp', { action })

export const isWorking = async () => (await getHealth()).busy

const WATCH_MS = 3000

/** Keeps asking whether the app is working for as long as something waits for the end of it. */
export function useWorkWatch(waiting: boolean, onAnswer: (working: boolean) => void) {
  const latest = useRef(onAnswer)
  useEffect(() => {
    latest.current = onAnswer
  })
  useEffect(() => {
    if (!waiting) return
    const timer = setInterval(() => {
      // No answer changes nothing: the next one may come through.
      isWorking().then((working) => latest.current(working), () => undefined)
    }, WATCH_MS)
    return () => clearInterval(timer)
  }, [waiting])
}
