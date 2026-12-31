import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { mediaUrl, request } from './client'

/** See docs/API.md. */
export interface Logo {
  id: string
  width: number
  height: number
  url: string
}

const LOGO = ['logo']
const SETTINGS = ['settings']

export const useLogo = () =>
  useQuery({
    queryKey: LOGO,
    queryFn: async () => {
      const logo = await request<Logo | null>('GET', '/api/branding/logo')
      return logo && { ...logo, url: mediaUrl(logo.url) }
    },
  })

function useLogoAction<T = void>(action: (input: T) => Promise<unknown>) {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: action,
    onSuccess: () =>
      Promise.all([LOGO, SETTINGS].map((queryKey) => queries.invalidateQueries({ queryKey }))),
  })
}

export const useSetLogo = () =>
  useLogoAction((path: string) => request('POST', '/api/branding/logo', { path }))
export const useRemoveLogo = () =>
  useLogoAction(() => request('DELETE', '/api/branding/logo'))
