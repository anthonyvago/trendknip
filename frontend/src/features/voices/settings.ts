import type { CreateLanguage } from '../../api/create'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { useVoices } from '../../api/voices'

export const DEFAULT_COUNT = 10
export const MOST_VOICES = 100
const NONE: string[] = []

/** How many voices the user wants to choose from, and their favourites. */
export function useVoiceSettings() {
  const create = useSettings().data?.create
  const { mutate } = useUpdateSettings()
  const favourites = create?.favourite_voices ?? NONE
  return {
    count: create?.voice_count ?? DEFAULT_COUNT,
    setCount: (voice_count: number) => mutate({ create: { voice_count } }),
    favourites,
    toggleFavourite: (id: string) =>
      mutate({
        create: {
          favourite_voices: favourites.includes(id)
            ? favourites.filter((other) => other !== id)
            : [...favourites, id],
        },
      }),
  }
}

/**
 * The voices to choose from. Only with more than ten, which is `many`, does the number that
 * the user wants to see count, and is there something to search.
 */
export function useVoiceList(
  language: CreateLanguage,
  filter: { search: string; gender: string },
) {
  const { count } = useVoiceSettings()
  const limit = Math.max(count, DEFAULT_COUNT)
  const many = (useVoices(language, limit).data?.total ?? 0) > DEFAULT_COUNT
  const { data, error, isPending, refetch } = useVoices(language, limit, filter)
  const voices = many ? data?.voices.slice(0, count) : data?.voices
  return { voices, total: data?.total ?? 0, many, error, isPending, refetch }
}
