import { describe, expect, it } from 'vitest'

import cases from '../../../../backend/tests/data/timeline.json'
import { lengthOf, toClip, toSource, type Timeline } from './clipTime'

describe('the same answers as the backend', () => {
  it.each(cases.map((item, index) => ({ ...item, index })))('case $index', (item) => {
    const timeline: Timeline = {
      start: item.start_s,
      end: item.end_s,
      intro: item.intro_s,
      cuts: item.cuts.map(([start_s, end_s]) => ({ start_s: start_s!, end_s: end_s! })),
    }
    expect(lengthOf(timeline)).toBeCloseTo(item.duration_s)
    for (const [source, clip] of item.to_clip) expect(toClip(timeline, source!)).toBeCloseTo(clip!)
    for (const [clip, source] of item.to_source) {
      expect(toSource(timeline, clip!)).toBeCloseTo(source!)
    }
  })
})

it('goes there and back, whatever the cuts', () => {
  // A fixed series, so a failure can be repeated.
  let seed = 7
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  for (let round = 0; round < 200; round++) {
    const count = 2 + 2 * Math.floor(random() * 10)
    const edges = Array.from({ length: count }, () => random() * 90).sort((a, b) => a - b)
    const cuts = []
    for (let i = 1; i + 1 < edges.length - 1; i += 2) {
      cuts.push({ start_s: edges[i]!, end_s: edges[i + 1]! })
    }
    const timeline = { start: edges[0]!, end: edges.at(-1)!, cuts }
    let before = -Infinity
    for (let step = 0; step <= 100; step++) {
      const time = timeline.start + (step / 100) * (timeline.end - timeline.start)
      const shown = toClip(timeline, time)
      expect(shown).toBeGreaterThanOrEqual(before - 1e-9)
      before = shown
      expect(toClip(timeline, toSource(timeline, shown))).toBeCloseTo(shown)
      if (!cuts.some((cut) => time >= cut.start_s && time <= cut.end_s)) {
        expect(toSource(timeline, shown)).toBeCloseTo(time)
      }
    }
  }
})
