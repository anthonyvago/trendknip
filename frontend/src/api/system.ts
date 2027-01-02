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

/** Work that only this window knows of, such as files that wait to be copied. */
const localWork = new Set<string>()

export function setLocalWork(kind: string, working: boolean) {
  if (working) localWork.add(kind)
  else localWork.delete(kind)
}

export async function getHealth({ signal }: { signal?: AbortSignal } = {}): Promise<Health> {
  const health = await request<Health>('GET', '/api/health', undefined, signal)
  const work = [...new Set([...localWork, ...health.work])]
  return { ...health, work, busy: work.length > 0 }
}
export const getSystem = () => request<SystemReport>('GET', '/api/system')

/** The version of the app. Undefined until the backend answers. */
export const useVersion = () =>
  useQuery({ queryKey: ['health'], queryFn: getHealth, select: ({ version }) => version }).data
