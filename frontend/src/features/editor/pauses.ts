/** What is cut out of a clip, by the same rules as `pipeline/pauses.py`. */
import type { Clip, Filler, Pause } from '../../api/clips'
import type { Cut } from './clipTime'
import type { Range } from './words'

type Choice = Pick<Clip, 'pauses' | 'kept_pauses'>

/** The pauses the user can choose from with this strength. */
export const pausesIn = (
  pauses: readonly Pause[],
  { start_word, end_word }: Range,
  strength: Clip['pauses'],
): Pause[] =>
  strength === 'keep'
    ? []
    : pauses.filter(
        ({ word, long }) =>
          word > start_word && word <= end_word && (long || strength === 'all'),
      )

export const removedPauses = (pauses: readonly Pause[], range: Range, choice: Choice): Pause[] =>
  pausesIn(pauses, range, choice.pauses).filter(({ word }) => !choice.kept_pauses.includes(word))

export const secondsOf = (cuts: readonly Cut[]) =>
  cuts.reduce((sum, { start_s, end_s }) => sum + end_s - start_s, 0)

/** Two pauses before the same word, with a cough in between, are one choice. */
export function byWord(pauses: readonly Pause[]): { word: number; pauses: Pause[] }[] {
  const groups = new Map<number, Pause[]>()
  for (const pause of pauses) groups.set(pause.word, [...(groups.get(pause.word) ?? []), pause])
  return [...groups].map(([word, found]) => ({ word, pauses: found }))
}

/** Add or remove a pause or filler word that stays. */
export const keepWord = (kept: readonly number[], word: number, keep: boolean): number[] =>
  keep ? [...new Set([...kept, word])].sort((a, b) => a - b) : kept.filter((other) => other !== word)

/** The filler words the user can choose from. The first and last word of a clip stay. */
export const fillersIn = (
  fillers: readonly Filler[],
  { start_word, end_word }: Range,
): Filler[] => fillers.filter(({ word, last_word }) => word > start_word && last_word < end_word)

export const removedFillers = (
  fillers: readonly Filler[],
  range: Range,
  choice: Pick<Clip, 'cut_fillers' | 'kept_fillers'>,
): Filler[] =>
  choice.cut_fillers
    ? fillersIn(fillers, range).filter(({ word }) => !choice.kept_fillers.includes(word))
    : []

/** Two cuts with less than this in between are one. */
const APART_S = 0.05

/** A filler word takes the silence around it along, so it can overlap with a pause. */
export function joinCuts(cuts: readonly Cut[]): Cut[] {
  const joined: Cut[] = []
  for (const { start_s, end_s } of [...cuts].sort((a, b) => a.start_s - b.start_s)) {
    const last = joined.at(-1)
    if (last && start_s < last.end_s + APART_S) last.end_s = Math.max(last.end_s, end_s)
    else joined.push({ start_s, end_s })
  }
  return joined
}

/** The corrections, with an empty text for every word that is cut out. */
export const withoutFillers = (
  edits: Clip['word_edits'],
  removed: readonly Filler[],
): Clip['word_edits'] =>
  removed.reduce(
    (all, { word, last_word }) => {
      for (let index = word; index <= last_word; index++) all[index] = ''
      return all
    },
    { ...edits },
  )
