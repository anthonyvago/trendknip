import { renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { useStepText, useTimeLeft } from './useStepText'

const left = (seconds: number) => renderHook(useTimeLeft).result.current(seconds)
const text = (...args: Parameters<ReturnType<typeof useStepText>>) =>
  renderHook(useStepText).result.current(...args)

const thinking = {
  part: 3,
  parts: 15,
  seconds: 130,
  model: 'gemma3:4b',
  server: 'http://homeserver:11434',
}

describe('time left', () => {
  it.each([
    [10, 'nog minder dan een minuut'],
    [60, 'nog ongeveer 1 minuut'],
    [190, 'nog ongeveer 3 minuten'],
    [12 * 60, 'nog ongeveer 10 minuten'],
    [58 * 60, 'nog ongeveer 1 uur'],
    [80 * 60, 'nog ongeveer 1 uur en 15 minuten'],
    [120 * 60, 'nog ongeveer 2 uur'],
  ])('%i seconds: %s', (seconds, expected) => expect(left(seconds)).toBe(expected))
})

describe('what a step is doing', () => {
  it('only tells the time when it is known', () => {
    expect(text({ stage_progress: 0.426, seconds_left: null })).toEqual(['42%'])
    expect(text({ stage_progress: 0.42, seconds_left: 300 })).toEqual([
      '42%, nog ongeveer 5 minuten',
    ])
    expect(text({ stage_progress: 0 })).toEqual([])
  })

  it('names the AI and the part it thinks about', () => {
    expect(text({ detail: 'thinking', thinking: { ...thinking, seconds: 20 } })).toEqual([
      'Deel 3 van 15. gemma3:4b op homeserver denkt na.',
    ])
    expect(text({ detail: 'thinking', thinking })).toEqual([
      'Deel 3 van 15. gemma3:4b op homeserver denkt al 2 minuten na.',
    ])
  })

  it('does not count when there is only one part', () => {
    expect(text({ detail: 'thinking', thinking: { ...thinking, parts: 1, part: 1 } })).toEqual([
      'gemma3:4b op homeserver denkt al 2 minuten na.',
    ])
  })

  it('reassures somebody who waits long', () => {
    const lines = text({ detail: 'thinking', thinking: { ...thinking, seconds: 200 } })
    expect(lines.at(-1)).toBe('Dit gaat langzaam, maar het werkt nog. Een kleiner model is sneller.')
  })
})
