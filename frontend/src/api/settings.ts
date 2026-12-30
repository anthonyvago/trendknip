import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'
import { checkYoutubeKey, refreshDiscover } from './discover'

export type Ratio = '9:16' | '1:1' | '16:9'
export type ProviderName = 'quick' | 'anthropic' | 'openai' | 'gemini' | 'ollama'
export type SecretName = 'anthropic' | 'openai' | 'gemini' | 'youtube_api_key' | 'postiz_api_key'

/** See docs/API.md. */
export interface Settings {
  general: {
    language: 'nl' | 'en' | null
    terms_accepted_at: string | null
    onboarding_done: boolean
    ai_notice_accepted: string[]
    run_in_background: boolean
  }
  active_provider: ProviderName
  providers: Record<string, { model: string; base_url: string | null }>
  whisper: { model: string; language: string; use_gpu: boolean; compute_type: string }
  clips: {
    min_duration_s: number
    max_duration_s: number
    max_clips: number
    extra_instructions: string
  }
  export: {
    ratio: Ratio
    caption_style: string
    loudness_lufs: number
    prefer_hardware_encoder: boolean
    crf: number
    write_srt: boolean
    directory: string | null
    filename_pattern: string
  }
  discover: {
    region: string
    interval_hours: 2 | 3 | 4 | 6
    hide_live: boolean
    hide_shorter_than_s: number
  }
  imports: {
    youtube_enabled: boolean
    youtube_consent_at: string | null
    delete_sources_after_days: number | null
  }
  publish: { postiz_mode: 'cloud' | 'self_hosted'; postiz_url: string }
  appearance: { follow_system: boolean; theme: string; light_theme: string; dark_theme: string }
  updates: { auto_check: boolean; auto_download: boolean; channel: 'stable' | 'beta' }
  keys_present: Record<SecretName, boolean>
}

type DeepPartial<T> = T extends unknown[] ? T : { [K in keyof T]?: DeepPartial<T[K]> }
export type SettingsPatch = DeepPartial<Omit<Settings, 'keys_present'>>

const KEY = ['settings']

export const useSettings = (enabled = true) =>
  useQuery({
    queryKey: KEY,
    enabled,
    queryFn: () => request<Settings>('GET', '/api/settings'),
    // Only the changes below change them. Asking again whenever a part of a screen
    // appears could bring back the old value while a change is being saved.
    staleTime: Infinity,
  })

export function useUpdateSettings() {
  const queries = useQueryClient()
  return useMutation({
    // One at a time: the backend reads, merges, and writes the whole file.
    scope: { id: 'settings' },
    mutationFn: (patch: SettingsPatch) => request<Settings>('PUT', '/api/settings', patch),
    // An answer that was already on its way would put the old settings back.
    onMutate: () => queries.cancelQueries({ queryKey: KEY }),
    onSuccess: (settings, patch) => {
      queries.setQueryData(KEY, settings)
      if (patch.discover) {
        void refreshDiscover(queries, { sync: patch.discover.region !== undefined })
      }
    },
  })
}

/** Store a key, or remove it with `null`. Keys can never be read back. */
export function useSetSecret() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: ({ name, value }: { name: SecretName; value: string | null }) =>
      value === null
        ? request<void>('DELETE', `/api/settings/secrets/${name}`)
        : request<void>('PUT', `/api/settings/secrets/${name}`, { value }),
    onSuccess: (_answer, { name, value }) => {
      if (name === 'youtube_api_key') {
        void checkYoutubeKey(queries, value !== null)
        void refreshDiscover(queries, { sync: value !== null })
      }
      return queries.invalidateQueries({ queryKey: KEY })
    },
  })
}
