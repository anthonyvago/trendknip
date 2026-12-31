import { request } from './client'
import type { Source } from './projects'
import type { RightsChoice } from './rights'

/** What a website tells about the video behind a link. See docs/API.md. */
export interface LinkVideo {
  link_id: string
  url: string
  /** Name of the website, for people. */
  site: string
  title: string
  channel: string | null
  duration_s: number | null
  estimated_bytes: number | null
  /** Only a licence that allows clips. */
  license: 'CC BY' | 'CC BY-SA' | 'CC0' | null
  /** The credit that such a licence asks for, exactly as it will be stored. */
  credit: string | null
  is_youtube: boolean
  /** The newest project of this video, if there is one. */
  project_job_id: string | null
}

export const checkLink = (url: string, signal: AbortSignal) =>
  request<LinkVideo>('POST', '/api/links/check', { url }, signal)

/** Make a source of the video behind a link, or use the one it already has. */
export const createLinkSource = (linkId: string, choice: RightsChoice) =>
  request<Source>('POST', `/api/links/${encodeURIComponent(linkId)}/source`, choice)
