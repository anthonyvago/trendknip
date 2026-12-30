import { request } from './client'

export interface Health {
  status: string
  version: string
  /** An analysis, export, or download runs. An app update would end it. */
  busy: boolean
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

export const getHealth = () => request<Health>('GET', '/api/health')
export const getSystem = () => request<SystemReport>('GET', '/api/system')
