import { describe, expect, it } from 'vitest'

import cases from '../../../../../backend/tests/data/voice.json'
import type { VoicePart } from '../../../api/voice'
import { lengthOf } from '../clipTime'
import { commentsOf, gainAt, introLength, placeVoice, withVoice } from './layout'

const partOf = (recording: string, place: string, at_s: number, duration_s: number): VoicePart => ({
  recording,
  place: place as VoicePart['place'],
  at_s,
  duration_s,
  word_edits: {},
})

describe('the same answers as the backend', () => {
  it.each(cases.place)('$name', ({ timeline: line, parts: items, placed, duration_s }) => {
    const parts = (items as [string, number, number][]).map((item, i) => partOf(String(i), ...item))
    const cuts = (line.cuts as [number, number][]).map(([start_s, end_s]) => ({ start_s, end_s }))
    const timeline = {
      start: line.start_s,
      end: line.end_s,
      cuts,
      intro: introLength(parts),
    }

    expect(lengthOf(timeline)).toBeCloseTo(duration_s)
    const found = placeVoice(timeline, parts)
    expect(found.map(({ part }) => Number(part.recording))).toEqual(placed.map(([i]) => i))
    found.forEach(({ start, end }, i) => {
      expect(start).toBeCloseTo(placed[i]![1]!)
      expect(end).toBeCloseTo(placed[i]![2]!)
    })
  })

  it('turns the clip down', () => {
    const comments = cases.gain.comments.map(([start, end]) => ({
      start: start!,
      end: end!,
    }))
    for (const [time, gain] of cases.gain.at) expect(gainAt(comments, time!)).toBeCloseTo(gain!, 4)
  })

  it('shows the captions of the one who speaks', () => {
    const { words, voice, result } = cases.captions
    const timed = (items: (string | number)[][]) =>
      items.map(([text, start, end], index) => ({
        index,
        text: String(text),
        start: Number(start),
        end: Number(end),
      }))
    const recording = {
      id: 'a',
      duration_s: voice.end_s - voice.start_s,
      words: timed(voice.words),
      words_error: null,
      url: '',
    }
    const placed = [
      {
        part: partOf('a', 'over', 0, 2),
        start: voice.start_s,
        end: voice.end_s,
      },
    ]

    const found = withVoice(timed(words), placed, new Map([['a', recording]]))

    expect(found.map(({ text }) => text)).toEqual(result.map(([text]) => text))
    found.forEach(({ start, end }, i) => {
      expect(start).toBeCloseTo(Number(result[i]![1]))
      expect(end).toBeCloseTo(Number(result[i]![2]))
    })
    expect(new Set(found.map(({ index }) => index)).size).toBe(found.length)
    expect(commentsOf(placed)).toHaveLength(1)
  })
})
