import type { CreateLanguage } from '../../api/create'
import { isDownloading, useModels } from '../../api/models'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { useVoices, type Voice, type VoiceSet } from '../../api/voices'

const NONE: string[] = []

/** The voices that the user marked or used. */
export function useFavourites() {
  const { mutate } = useUpdateSettings()
  const favourites = useSettings().data?.create?.favourite_voices ?? NONE
  return {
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

export interface KnownSet extends VoiceSet {
  /** From 0 to 1, while it is being downloaded. */
  progress: number | null
  error_code: string | null
}

/** The sets with how far their download is. */
export function useVoiceSets(language: CreateLanguage) {
  const list = useVoices(language).data
  const models = useModels().data
  const sets: KnownSet[] = (list?.sets ?? []).map((set) => {
    const model = models?.find(({ id }) => id === set.model_id)
    return {
      ...set,
      installed: model?.installed ?? set.installed,
      progress: model && isDownloading(model) ? (model.download?.progress ?? 0) : null,
      error_code: model?.download?.error_code ?? null,
    }
  })
  return {
    sets,
    /** What has to be downloaded before this voice can speak. */
    missingFor: (voiceId: string | undefined) => {
      const source = voiceId?.split(':')[0]
      const set = sets.find(({ id }) => id === source)
      return set && !set.installed ? set : undefined
    },
  }
}

/** The groups of the list, in order. Every voice is in one of them. */
export const GROUPS = ['now', 'favourites', 'f', 'm', 'british', 'australian', 'system'] as const
export type Group = (typeof GROUPS)[number]

export function groupOf(voice: Voice, first: (string | undefined)[], favourites: string[]): Group {
  if (first.includes(voice.id)) return 'now'
  if (favourites.includes(voice.id)) return 'favourites'
  if (voice.source === 'system') return 'system'
  if (voice.accent === 'british' || voice.accent === 'australian') return voice.accent
  return voice.gender === 'm' ? 'm' : 'f'
}
