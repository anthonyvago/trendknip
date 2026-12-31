import { useQuery } from '@tanstack/react-query'

import { request } from './client'

export interface Health {
  status: string
  version: string
  /** An analysis, export, or download runs. An app update would end it. */
  busy: boolean
  /** What runs, as in docs/API.md. A newer backend may know more kinds. */
  work: string[]
}

export interface SystemReport {
  ready: boolean
  python_version: string
  platform: string
  ffmpeg_version: string | null
  has_libass: boolean
  nvenc_works: boolean
  accel: 'cuda' | 'mps' | 'cpu'
  gpu_name: string | null
  compute_type: string
}

export const getHealth = ({ signal }: { signal?: AbortSignal } = {}) =>
  request<Health>('GET', '/api/health', undefined, signal)
export const getSystem = () => request<SystemReport>('GET', '/api/system')

/** The version of the app. Undefined until the backend answers. */
export const useVersion = () =>
  useQuery({ queryKey: ['health'], queryFn: getHealth, select: ({ version }) => version }).data
