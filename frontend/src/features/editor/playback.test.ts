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

it('plays only a part, and forgets that when the user goes elsewhere', () => {
  const video = new FakeVideo()
  const playback = new Playback()
  playback.attach(video as unknown as HTMLVideoElement)
  playback.setTimeline({ start: 0, end: 20, cuts: [{ start_s: 6, end_s: 8 }] })
  const run = () => {
    for (let i = 0; i < 400 && frame; i++) {
      video.position += 0.1
      const next = frame
      frame = null
      next()
    }
  }

  playback.playPart(5, 9)
  run()
  expect(playback.time).toBe(9)
  expect(video.jumps).toContain(8)

  playback.play()
  run()
  expect(playback.time).toBe(20)

  playback.playPart(17, 20)
  playback.seek(3)
  run()
  expect(playback.time).toBe(20)
  // The last seconds can be played again right after they ended.
  playback.playPart(17, 20)
  expect(playback.time).toBeCloseTo(17)
})

class FakeAudio {
  static all: FakeAudio[] = []
  position = 0
  volume = 1
  paused = true
  seeking = false
  readyState = 4
  starts: number[] = []
  constructor(public src: string) {
    FakeAudio.all.push(this)
  }
  get currentTime() {
    return this.position
  }
  set currentTime(time: number) {
    this.position = time
  }
  play = () => {
    this.paused = false
    this.starts.push(this.position)
    return Promise.resolve()
  }
  pause = () => void (this.paused = true)
}

it('plays the introduction, then the clip, and turns it down for a comment', () => {
  FakeAudio.all = []
  vi.stubGlobal('Audio', FakeAudio)
  let clock = 0
  vi.spyOn(performance, 'now').mockImplementation(() => clock)
  const video = new FakeVideo()
  let videoPlays = false
  video.play = () => ((videoPlays = true), Promise.resolve())
  const playback = new Playback()
  playback.attach(video as unknown as HTMLVideoElement)
  const partOf = (recording: string, place: 'before' | 'over', at_s: number, duration_s: number) => ({
    recording,
    place,
    at_s,
    duration_s,
    word_edits: {},
  })
  playback.setTimeline({ start: 10, end: 16, cuts: [], intro: 2 })
  playback.setVoices(
    [
      { part: partOf('a', 'before', 0, 2), start: 0, end: 2 },
      { part: partOf('b', 'over', 12, 1), start: 4, end: 5 },
    ],
    new Map([
      ['a', 'http://x/a'],
      ['b', 'http://x/b'],
    ]),
  )
  const [intro, comment] = FakeAudio.all as [FakeAudio, FakeAudio]
  playback.rewind()
  playback.play()

  const seen: { at: number; volume: number; video: boolean }[] = []
  for (let i = 0; i < 200 && frame; i++) {
    clock += 100
    if (videoPlays) video.position += 0.1
    for (const audio of [intro, comment]) if (!audio.paused) audio.position += 0.1
    const next = frame
    frame = null
    next()
    seen.push({ at: playback.clipTime, volume: video.volume, video: videoPlays })
  }

  // The video waits, and the time of the clip never goes back.
  expect(seen.filter(({ at }) => at < 1.95).every((moment) => !moment.video)).toBe(true)
  expect(seen.slice(1).every(({ at }, i) => at >= seen[i]!.at - 0.05)).toBe(true)
  expect(intro.starts).toEqual([0])
  expect(comment.starts).toHaveLength(1)
  expect(comment.starts[0]).toBeLessThan(0.11)
  expect(seen.find(({ at }) => at > 4.2 && at < 4.8)?.volume).toBeCloseTo(0.126)
  expect(seen.find(({ at }) => at > 5.4)?.volume).toBe(1)
  expect(intro.paused && comment.paused && !playback.playing).toBe(true)

  // Through the introduction with the arrow keys as well.
  playback.seek(10.4)
  playback.step(-1)
  expect(playback.lead).toBeCloseTo(1.4)
  playback.step(1)
  expect([playback.lead, playback.time]).toEqual([null, expect.closeTo(10.4)])
  vi.restoreAllMocks()
})
