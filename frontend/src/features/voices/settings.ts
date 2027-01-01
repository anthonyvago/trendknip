import { useSettings, useUpdateSettings } from '../../api/settings'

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
