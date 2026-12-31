import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { Playback } from './playback'
import { placeVoice } from './voice/layout'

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

it('goes along when the start of the clip moves', () => {
  const playback = new Playback()
  playback.attach(new FakeVideo() as unknown as HTMLVideoElement)
  const clip = (start: number) => playback.setTimeline({ start, end: 20, cuts: [] })
  clip(1)
  playback.seek(1)

  clip(7) // a better sentence, later
  expect(playback.time).toBe(7)
  clip(5) // and back again
  expect(playback.time).toBe(5)
  playback.seek(8)
  clip(9) // what the user was at is no longer in the clip
  expect(playback.time).toBe(9)

  playback.seek(15)
  clip(10)
  expect(playback.time).toBe(15)
  playback.seek(3) // listening to what comes before the clip
  clip(11)
  expect(playback.time).toBe(3)
})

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

  // In the time of the clip, which misses the two seconds of the cut.
  playback.playPart(5, 7)
  run()
  expect(playback.time).toBe(9)
  expect(video.jumps).toContain(8)

  playback.play()
  run()
  expect(playback.time).toBe(20)

  playback.playPart(15, 18)
  playback.seek(3)
  run()
  expect(playback.time).toBe(20)
  // The last seconds can be played again right after they ended.
  playback.playPart(15, 18)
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

describe('a part of a clip with an introduction of two seconds', () => {
  let clock = 0
  let video: FakeVideo
  let videoPlays: boolean
  let playback: Playback
  beforeEach(() => {
    clock = 0
    vi.spyOn(performance, 'now').mockImplementation(() => clock)
    video = new FakeVideo()
    videoPlays = false
    video.play = () => ((videoPlays = true), Promise.resolve())
    video.pause = () => ((videoPlays = false), undefined)
    playback = new Playback()
    playback.attach(video as unknown as HTMLVideoElement)
    playback.setTimeline({ start: 10, end: 20, cuts: [], intro: 2 })
  })
  afterEach(() => void vi.restoreAllMocks())

  const frames = (most = 400) => {
    for (let i = 0; i < most && frame; i++) {
      clock += 100
      if (videoPlays) video.position += 0.1
      const next = frame
      frame = null
      next()
    }
  }

  it('goes from the introduction into the video, and stops there', () => {
    playback.playPart(0, 3)
    expect(playback.lead).toBe(0)
    frames()
    expect([playback.playing, videoPlays, playback.lead]).toEqual([false, false, null])
    expect(playback.time).toBe(11)
    expect(playback.clipTime).toBe(3)
  })

  it('stops inside a long introduction, without starting the video', () => {
    playback.setTimeline({ start: 10, end: 20, cuts: [], intro: 8 })
    playback.playPart(0, 3)
    frames()
    expect([playback.playing, videoPlays, playback.lead]).toEqual([false, false, 3])
    // Playing goes on from there, to the end.
    playback.play()
    frames()
    expect([playback.lead, playback.time]).toEqual([null, 20])
  })

  it('plays the last seconds of the video', () => {
    playback.playPart(9, 12)
    expect(playback.time).toBe(17)
    frames()
    expect([playback.playing, playback.time]).toEqual([false, 20])
  })

  it('forgets the part when the user goes into the introduction meanwhile', () => {
    playback.playPart(5, 7)
    frames(3)
    playback.seekClip(1)
    expect([playback.lead, videoPlays, playback.playing]).toEqual([1, false, true])
    frames()
    expect(playback.time).toBe(20)
  })

  it('goes on with the video when the introduction is removed while it plays', () => {
    playback.rewind()
    playback.play()
    frames(3)
    playback.setTimeline({ start: 10, end: 20, cuts: [] })
    expect([playback.lead, videoPlays]).toEqual([null, true])
    frames()
    expect([playback.playing, playback.time]).toEqual([false, 20])
  })

  it('waits with the introduction while the video loads', () => {
    playback.rewind()
    playback.restore()
    expect([playback.lead, video.jumps.at(-1)]).toEqual([0, 10])
  })

  it('plays a comment on a filler word that is cut out, in the last seconds', () => {
    FakeAudio.all = []
    vi.stubGlobal('Audio', FakeAudio)
    const timeline = { start: 10, end: 20, cuts: [{ start_s: 18, end_s: 18.4 }], intro: 2 }
    const comment = { recording: 'c', place: 'over' as const, at_s: 18.2, duration_s: 0.5, word_edits: {} }
    const placed = placeVoice(timeline, [comment])
    expect(placed[0]!.start).toBeCloseTo(10)
    playback.setTimeline(timeline)
    playback.setVoices(placed, new Map([['c', 'http://x/c']]))
    const [sound] = FakeAudio.all as [FakeAudio]

    playback.playPart(8.6, 11.6)
    frames()
    expect(video.jumps).toContain(18.4)
    expect(sound.starts).toHaveLength(1)
    expect([playback.playing, playback.time]).toEqual([false, 20])
  })

  it('stops at a cut', () => {
    playback.setTimeline({ start: 10, end: 20, cuts: [{ start_s: 11, end_s: 13 }], intro: 2 })
    playback.playPart(0, 3)
    frames()
    expect([playback.playing, playback.clipTime]).toEqual([false, 3])
  })
})
