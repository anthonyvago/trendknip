/**
 * Where the user's own voice goes, how loud the clip is meanwhile, and which captions
 * show, by the same rules as `pipeline/voice.py` in the backend.
 * `backend/tests/data/voice.json` tests both. Times are seconds of the finished clip,
 * unless a name says otherwise.
 */
import type { Recording, VoicePart } from '../../../api/voice'
import type { TimedWord } from '../captions/layout'
import { lengthOf, toClip, type Timeline } from '../clipTime'

/** How loud the clip stays under a comment, which is 18 dB softer. */
const DUCKED = 0.126
/** How long the sound of the clip takes to go down before a comment, and to come back. */
const RAMP_S = 0.25

/** A recording at its place in the finished clip. */
export interface Placed {
  part: VoicePart
  start: number
  end: number
}

export const introLength = (parts: readonly VoicePart[]) =>
  parts.find(({ place }) => place === 'before')?.duration_s ?? 0

/** The recordings that are heard, in order. A comment whose moment is not in the clip is not. */
export function placeVoice(timeline: Timeline, parts: readonly VoicePart[]): Placed[] {
  const intro = parts.find(({ place }) => place === 'before')
  const placed: Placed[] = intro ? [{ part: intro, start: 0, end: intro.duration_s }] : []
  const length = lengthOf(timeline)
  let free = timeline.intro ?? 0
  const comments = parts
    .filter(({ place, at_s }) => place === 'over' && at_s >= timeline.start && at_s < timeline.end)
    .sort((a, b) => a.at_s - b.at_s)
  for (const part of comments) {
    const start = Math.max(free, Math.min(toClip(timeline, part.at_s), length - part.duration_s))
    free = Math.min(length, start + part.duration_s)
    if (free > start) placed.push({ part, start, end: free })
  }
  return placed
}

export const commentsOf = (placed: readonly Placed[]) =>
  placed.filter(({ part }) => part.place === 'over')

/** How loud the clip itself is, 0..1. */
export const gainAt = (comments: readonly { start: number; end: number }[], time: number) =>
  comments.reduce((gain, { start, end }) => {
    const away = Math.max(start - time, time - end, 0)
    return Math.min(gain, DUCKED + (1 - DUCKED) * Math.min(1, away / RAMP_S))
  }, 1)

/** What an earlier word of the clip or the transcript can never have as its index. */
const FIRST_INDEX = 1e9

/** The words of a placed recording, corrected, in the time of the recording. */
export const spokenWords = ({ words }: Recording, { word_edits }: VoicePart) =>
  words
    .map((word, index) => ({ ...word, text: word_edits[index] ?? word.text }))
    .filter(({ text }) => text.trim() !== '')

/** The captions of the clip and of the voice. During a comment only the comment has them. */
export function withVoice(
  words: readonly TimedWord[],
  placed: readonly Placed[],
  recordings: ReadonlyMap<string, Recording>,
): TimedWord[] {
  if (!placed.length) return [...words]
  const own = words
    .filter(({ start, end }) => {
      const middle = (start + end) / 2
      return !placed.some((voice) => middle >= voice.start && middle < voice.end)
    })
    .map((word) =>
      placed.reduce((kept, voice) => {
        if (kept.start < voice.start) return { ...kept, end: Math.min(kept.end, voice.start) }
        return kept.start < voice.end ? { ...kept, start: voice.end } : kept
      }, word),
    )
  let index = FIRST_INDEX
  const voices = placed.flatMap(({ part, start, end }, number) => {
    const recording = recordings.get(part.recording)
    if (!recording) return []
    return spokenWords(recording, part)
      .map((word) => ({
        index: index++,
        text: word.text,
        start: start + word.start,
        end: Math.min(end, start + word.end),
        // Another speaker, so a caption never holds words of both.
        speaker: `voice-${number}`,
      }))
      .filter((word) => word.start < end)
  })
  return [...own, ...voices].sort((a, b) => a.start - b.start)
}
