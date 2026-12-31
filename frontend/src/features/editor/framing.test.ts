import { describe, expect, it } from 'vitest'

import type { CropSegment } from '../../api/clips'
import { cropAt, dragFraming, manualFrom, roomToMove } from './framing'

const source = { width: 1920, height: 1080 }
const segment = (fields: Partial<CropSegment>): CropSegment => ({
  start_s: 0,
  end_s: 2,
  width: 608,
  height: 1080,
  keyframes: [{ t: 0, x: 0, y: 0 }],
  fit: false,
  strategy: 'track',
  ...fields,
})
const automatic = {
  startS: 10,
  path: {
    source_width: 1920,
    source_height: 1080,
    warning: null,
    faces: null,
    segments: [
      segment({
        keyframes: [
          { t: 0, x: 0, y: 0 },
          { t: 2, x: 192, y: 0 },
        ],
      }),
      segment({ start_s: 2, end_s: 4, keyframes: [{ t: 2, x: 960, y: 0 }] }),
      segment({ start_s: 4, end_s: 6, fit: true }),
    ],
  },
}
const auto = { ratio: '9:16', framing: { mode: 'auto', x: 0.5, y: 0.5 } } as const

describe('framing', () => {
  it('pans within a shot and jumps at a cut', () => {
    const at = (time: number) => cropAt(auto, source, automatic, time)
    expect(at(11)?.x).toBeCloseTo(0.05)
    expect(at(11.999)?.x).toBeCloseTo(0.1, 2)
    expect(at(12)?.x).toBeCloseTo(0.5)
    expect(at(14.5)).toBeNull()
  })

  it('uses the centre until the automatic path is there', () => {
    expect(cropAt(auto, source, undefined, 0)?.x).toBeCloseTo((1 - 608 / 1920) / 2)
  })

  it('follows a drag and stops at the edge', () => {
    const start = { mode: 'manual', x: 0.5, y: 0.5 } as const
    expect(dragFraming(start, source, '9:16', 0.1, 0).x).toBeLessThan(0.5)
    expect(dragFraming(start, source, '9:16', -9, 0)).toEqual({ mode: 'manual', x: 1, y: 0.5 })
  })

  it('starts choosing from what is on screen', () => {
    const crop = cropAt(auto, source, automatic, 12.5)
    const framing = manualFrom(crop, source, '9:16')
    expect(cropAt({ ratio: '9:16', framing }, source, undefined, 0)?.x).toBeCloseTo(0.5, 2)
  })

  it('has no room when the picture already fits', () => {
    expect(roomToMove(source, '16:9')).toEqual({ x: 0, y: 0 })
  })
})
