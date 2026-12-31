import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'

/** See docs/API.md, "Results". What the user reads in YouTube Studio. */
export interface Figures {
  views: number | null
  engaged_views: number | null
  viewed_percent: number | null
  average_percent: number | null
}

export interface ResultRow {
  clip_id: string
  channel_id: string
  clip_title: string
  source_title: string
  published_at: string | null
  remote_url: string | null
  figures: Figures | null
}

export interface Comparison {
  subject: 'question' | 'opening' | 'text' | 'voice' | 'pauses' | 'length' | 'score'
  metric: 'viewed_percent' | 'average_percent'
  verdict: 'too_few' | 'unclear' | 'first' | 'second'
  first_count: number
  second_count: number
  first_median: number | null
  second_median: number | null
  split: number | null
  /** The kind that is mostly older, so that something else may have changed since. */
  older: 'first' | 'second' | null
}

export interface ChannelResults {
  channel_id: string
  channel_name: string
  rows: ResultRow[]
  /** Clips with a percentage. */
  filled: number
  comparisons: Comparison[]
}

const KEY = ['results']

export const useResults = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () =>
      request<{ enough: number; step: number; channels: ChannelResults[] }>(
        'GET',
        '/api/results',
      ),
  })

export function useSaveResult() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: (result: { clip_id: string; channel_id: string; figures: Figures }) =>
      request<void>('PUT', '/api/results', result),
    onSuccess: () => queries.invalidateQueries({ queryKey: KEY }),
  })
}
