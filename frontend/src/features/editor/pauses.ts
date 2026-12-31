/** Which pauses are cut out of a clip, by the same rules as `pipeline/pauses.py`. */
import type { Clip, Pause } from '../../api/clips'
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

export const secondsOf = (pauses: readonly Pause[]) =>
  pauses.reduce((sum, { start_s, end_s }) => sum + end_s - start_s, 0)

/** Two pauses before the same word, with a cough in between, are one choice. */
export function byWord(pauses: readonly Pause[]): { word: number; pauses: Pause[] }[] {
  const groups = new Map<number, Pause[]>()
  for (const pause of pauses) groups.set(pause.word, [...(groups.get(pause.word) ?? []), pause])
  return [...groups].map(([word, found]) => ({ word, pauses: found }))
}

export const keepPause = (kept: readonly number[], word: number, keep: boolean): number[] =>
  keep ? [...new Set([...kept, word])].sort((a, b) => a - b) : kept.filter((other) => other !== word)
