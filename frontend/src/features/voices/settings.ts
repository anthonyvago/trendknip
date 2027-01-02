import { useSettings, useUpdateSettings } from '../../api/settings'
import { useSets, type Voice, type VoiceSet } from '../../api/voices'

const NONE: string[] = []
const NO_SETS: VoiceSet[] = []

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

/** The sets of voices, and what a voice needs before it can speak. */
export function useVoiceSets() {
  const { automatic = true, sets = NO_SETS } = useSets().data ?? {}
  const find = (voiceId: string | undefined) => {
    const source = voiceId?.split(':')[0]
    return sets.find(({ id }) => id === source)
  }
  return {
    automatic,
    sets,
    /** The set of this voice, when it cannot be used just like that. */
    pendingFor: (voiceId: string | undefined) => {
      const set = find(voiceId)
      return set && (set.state !== 'ready' || needsTerms(set)) ? set : undefined
    },
  }
}

export const needsTerms = (set: VoiceSet | undefined) => Boolean(set?.needs_terms && !set.accepted)
/** What goes along with a wish for a voice: the note next to the button asked for it. */
export const consentFor = (set: VoiceSet | undefined) => ({
  confirm_download: set?.state === 'away',
  accept_terms: needsTerms(set),
})
export const isOnItsWay = ({ state }: VoiceSet) =>
  state === 'coming' || state === 'queued' || state === 'retrying'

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
