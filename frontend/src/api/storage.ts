import { useQuery } from '@tanstack/react-query'

import { request } from './client'

export interface Storage {
  root: string
  free_bytes: number
  media_bytes: number
  work_bytes: number
  exports_bytes: number
  models_bytes: number
}

export const useStorage = () =>
  useQuery({ queryKey: ['storage'], queryFn: () => request<Storage>('GET', '/api/storage') })
