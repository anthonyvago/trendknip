/**
 * The speech model makes the same mistake every time, mostly with names. After one
 * correction, this finds the other places with that word in the clips of the project.
 */
import type { Clip, TranscriptWord } from '../../api/clips'

/** A correction the user just made, in one clip. */
export interface Correction {
  clipId: string
  /** The word in the transcript. */
  index: number
  before: string
  after: string
}

export interface Everywhere {
  /** The new corrections of every clip that changes. */
  changes: { clipId: string; edits: { word_edits: Clip['word_edits'] } }[]
  /** Clips next to the one that is open. */
  otherClips: number
  /** Places in the clip that is open. */
  here: number
}

/** Shorter words are often the small ones that are right in most other places. */
const SHORTEST = 4

const PARTS = /^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/su
/** The word without the punctuation around it. */
const split = (text: string) => {
  const [, before = '', core = '', after = ''] = PARTS.exec(text.trim()) ?? []
  return { before, core, after }
}
const startsUpper = (text: string) => {
  const first = text.charAt(0)
  return first !== first.toLowerCase()
}
const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1)
const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
const endsSentence = (text: string | undefined) => text === undefined || /[.!?…]["'”’)]*$/.test(text)

export function findEverywhere(
  { clipId, index, before, after }: Correction,
  words: readonly TranscriptWord[],
  clips: readonly Clip[],
): Everywhere | null {
  const from = split(before).core
  const to = split(after).core
  if (!from || !to || from === to) return null

  const at = words.findIndex((word) => word.index === index)
  // In the middle of a sentence only a name has a capital. At its start nobody knows, unless
  // the user added the capital.
  const isName = startsUpper(to) && (!startsUpper(from) || !endsSentence(words[at - 1]?.original))
  if (from.length < SHORTEST && !isName) return null
  // Only a capital was taken away. Elsewhere it can be the start of a sentence.
  if (!isName && from.toLowerCase() === to.toLowerCase()) return null

  const result: Everywhere = { changes: [], otherClips: 0, here: 0 }
  for (const clip of clips) {
    const word_edits = { ...clip.word_edits }
    let places = 0
    for (const word of words) {
      if (word.index < clip.start_word || word.index > clip.end_word) continue
      if (clip.id === clipId && word.index === index) continue
      // What the user made of this word earlier counts, so a second try reaches it too.
      const parts = split(word_edits[word.index] ?? word.original)
      if (parts.core.toLowerCase() !== from.toLowerCase()) continue
      const core = isName ? to : startsUpper(parts.core) ? upperFirst(to) : lowerFirst(to)
      if (core === parts.core) continue
      word_edits[word.index] = parts.before + core + parts.after
      places += 1
    }
    if (!places) continue
    result.changes.push({ clipId: clip.id, edits: { word_edits } })
    if (clip.id === clipId) result.here = places
    else result.otherClips += 1
  }
  return result.changes.length ? result : null
}
