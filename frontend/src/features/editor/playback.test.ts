import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { Playback } from './playback'

/** A video that goes on 0.1 second per frame. A jump lands a little early, as it can. */
class FakeVideo {
  position = 0
  volume = 1
  seeking = false
  ended = false
  jumps: number[] = []
  get currentTime() {
    return this.position
  }
  set currentTime(time: number) {
    this.jumps.push(time)
    this.position = time - 0.02
  }
  play = () => Promise.resolve()
  pause = () => undefined
}

let frame: (() => void) | null = null
beforeEach(() => {
  vi.stubGlobal('requestAnimationFrame', (next: () => void) => {
    frame = next
    return 1
  })
  vi.stubGlobal('cancelAnimationFrame', () => (frame = null))
})
afterEach(() => vi.unstubAllGlobals())

it('jumps over every cut once and stops at the end', () => {
  const video = new FakeVideo()
  const playback = new Playback()
  playback.attach(video as unknown as HTMLVideoElement)
  playback.setTimeline({
    start: 1,
    end: 6,
    cuts: [
      { start_s: 2, end_s: 3 },
      { start_s: 4, end_s: 4.5 },
    ],
  })
  playback.seek(1)
  video.jumps = []

  playback.play()
  const seen: number[] = []
  for (let i = 0; i < 100 && frame; i++) {
    video.position += 0.1
    const next = frame
    frame = null
    next()
    seen.push(playback.time)
  }

  expect(video.jumps).toEqual([3, 4.5, 6])
  expect(seen.some((time) => time > 2.05 && time < 2.95)).toBe(false)
  expect(playback.playing).toBe(false)
  expect(playback.time).toBe(6)
})
