import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client'
import { checkYoutubeKey, refreshDiscover } from './discover'

export type PauseStrength = 'keep' | 'long' | 'all'
export type Ratio = '9:16' | '1:1' | '16:9'
export type ProviderName = 'quick' | 'ollama'
export type SecretName =
  | 'youtube_api_key'
  | 'postiz_api_key'
  | 'pexels_api_key'
  | 'pixabay_api_key'

/** See docs/API.md. */
export interface Settings {
  general: {
    language: 'nl' | 'en' | null
    terms_accepted_at: string | null
    onboarding_done: boolean
    ai_notice_accepted: string[]
    /** The same for pictures, which is another question. */
    ai_pictures_accepted: string[]
    run_in_background: boolean
  }
  active_provider: ProviderName
  providers: Record<string, { model: string; base_url: string | null }>
  whisper: { model: string; language: string; use_gpu: boolean; use_apple_gpu: boolean; compute_type: string }
  clips: {
    min_duration_s: number
    max_duration_s: number
    max_clips: number
    extra_instructions: string
    channel_topic: string
  }
  export: {
    ratio: Ratio
    caption_style: string
    pauses: PauseStrength
    loudness_lufs: number
    prefer_hardware_encoder: boolean
    crf: number
    write_srt: boolean
    /** Null is the default folder, which `default_folder` tells apart. */
    directory: string | null
    /** `ask`: still in the hidden folder of an older version, and the user can be asked. */
    default_folder: 'videos' | 'app' | 'ask'
    filename_pattern: string
  }
  branding: {
    /** Read only: only a new file changes it. */
    logo: { id: string; width: number; height: number } | null
    logo_default: boolean
    logo_size: number
    logo_margin: number
    logo_corner: 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'
    logo_opacity: number
  }
  /** Defaults for videos from a prompt. A voice of null is the first one of that language. */
  create: {
    voices: { en: string | null; nl: string | null }
    speed: number
    own_voice: boolean
    /** How many voices to choose from, 1 to 100. */
    favourite_voices: string[]
    /** The app gets all voices by itself. */
    auto_voices: boolean
    pictures: string[]
    sound: 'none' | 'soft'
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
  /** Server of ComfyUI, or empty. The backend completes what the user typed. */
  generate: { comfyui_url: string }
  publish: { postiz_url: string }
  appearance: { follow_system: boolean; theme: string; light_theme: string; dark_theme: string }
  updates: { auto_check: boolean; auto_download: boolean; channel: 'stable' | 'beta' }
  /** Read only. Where clips go now, and a better place to offer once. */
  export_folder: { path: string; suggested: string | null }
  /** Whether there is a key for the server in `key_servers.current`. */
  keys_present: Record<SecretName, boolean>
  /** Where a key goes now, and the server the stored key belongs to. It never goes anywhere else. */
  key_servers: Record<SecretName, { current: string | null; stored: string | null }>
  /** Stored keys of services that the app no longer uses. */
  old_keys: string[]
  /** Who gets the text of a video, and whether the user still has to be told. */
  ai_receivers: Record<
    Exclude<ProviderName, 'quick'>,
    { server: string | null; needs_notice: boolean }
  >
}

type DeepPartial<T> = T extends unknown[] ? T : { [K in keyof T]?: DeepPartial<T[K]> }
export type SettingsPatch = DeepPartial<Omit<Settings, 'keys_present' | 'key_servers' | 'ai_receivers' | 'export_folder'>>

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

/**
 * Store a key, or remove it with `null`. Keys can never be read back. `server` is the
 * one the user saw next to the field; the backend refuses the key when it changed.
 */
export function useSetSecret() {
  const queries = useQueryClient()
  return useMutation({
    mutationFn: ({
      name,
      value,
      server,
    }: {
      /** One of `old_keys` can only be removed. */
      name: SecretName | (string & {})
      value: string | null
      server?: string
    }) =>
      value === null
        ? request<void>('DELETE', `/api/settings/secrets/${name}`)
        : request<void>('PUT', `/api/settings/secrets/${name}`, { value, server }),
    onSuccess: (_answer, { name, value }) => {
      if (name === 'youtube_api_key') {
        void checkYoutubeKey(queries, value !== null)
        void refreshDiscover(queries, { sync: value !== null })
      }
    },
    // After a refusal too: the server may be another one by now.
    onSettled: () => queries.invalidateQueries({ queryKey: KEY }),
  })
}
