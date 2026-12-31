/** The user's own footage for videos from a prompt. See docs/API.md. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'

export interface Footage {
  id: string
  filename: string
  duration_s: number
  size_bytes: number
  /** The file is not where it was. */
  missing: boolean
}

const KEY = ['footage']

export const useFootage = () =>
  useQuery({ queryKey: KEY, queryFn: () => request<Footage[]>('GET', '/api/create/footage') })

/** Whether a source can be used depends on what is in the library, so the choices change too. */
function useRefresh() {
  const queries = useQueryClient()
  return () =>
    Promise.all([
      queries.invalidateQueries({ queryKey: KEY }),
      queries.invalidateQueries({ queryKey: ['create', 'choices'] }),
    ])
}

/** Adds files one after the other. The first one that fails stops the rest, and says why. */
export function useAddFootage() {
  const refresh = useRefresh()
  return useMutation({
    mutationFn: async (paths: string[]) => {
      for (const path of paths) await request<Footage>('POST', '/api/create/footage', { path })
    },
    onSettled: refresh,
  })
}

export function useRemoveFootage() {
  const refresh = useRefresh()
  return useMutation({
    mutationFn: (id: string) => request<void>('DELETE', `/api/create/footage/${id}`),
    onSettled: refresh,
  })
}
