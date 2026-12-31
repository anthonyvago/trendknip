import { useSyncExternalStore } from 'react'

import { toClip, toSource, type Timeline } from './clipTime'
import { commentsOf, gainAt, type Placed } from './voice/layout'

/** Not worth a jump. A jump can also land this much too early. */
const SKIP_MARGIN_S = 0.05
/** Close enough to the end to count as finished. */
const END_MARGIN_S = 0.05
/** A recording that is further than this from its place jumps back to it. */
const DRIFT_S = 0.15

/** A placed recording and what plays it. */
interface Voice extends Placed {
  audio: HTMLAudioElement
}

/**
 * Time and state of the video, outside React: parts of the screen follow only what
 * they need, so a playing video does not render the whole page for every frame.
 * Times are seconds in the source video.
 *
 * During an introduction the video waits at the start of the clip, and `lead` says how
 * far the introduction is.
 */
export class Playback {
  time = 0
  playing = false
  /** Seconds since the start of the introduction. Null outside it. */
  lead: number | null = null
  private voices: Voice[] = []
  /** Without any sound, for as long as it plays: the user is recording. */
  private silent = false
  private frameAt = 0
  private timeline: Timeline = { start: 0, end: 0, cuts: [] }
  private video: HTMLVideoElement | null = null
  private request = 0
  private volume = 1
  /** Where to stop when only a part is played, in the time of the finished clip. */
  private until: number | null = null
  private watchers = new Set<() => void>()

  subscribe = (onChange: () => void) => {
    this.watchers.add(onChange)
    return () => void this.watchers.delete(onChange)
  }

  private notify() {
    this.watchers.forEach((notify) => notify())
  }

  attach = (video: HTMLVideoElement | null) => {
    cancelAnimationFrame(this.request)
    this.video = video
    this.playing = false
    if (!video) return
    video.currentTime = this.time
    this.mix()
  }

  setTimeline(timeline: Timeline) {
    const { start: before } = this.timeline
    this.timeline = timeline
    // The introduction was removed or became shorter, or the clip starts elsewhere now.
    if (this.lead !== null && this.lead >= this.intro) return this.jump(timeline.start)
    if (this.lead !== null && this.time !== timeline.start) this.showStart()
    // Whoever stands at the start, or in what was just cut off, expects to hear the new start.
    const atStart = this.time >= before - END_MARGIN_S && this.time <= before + END_MARGIN_S
    const cutOff = this.time >= before && this.time < timeline.start
    const moved = this.lead === null && timeline.start !== before
    if (moved && !this.playing && (atStart || cutOff)) return this.jump(timeline.start)
    this.notify()
  }

  /** The user's own voice. `urls` gives the sound of each recording, by its id. */
  setVoices(placed: readonly Placed[], urls: ReadonlyMap<string, string>) {
    const before = [...this.voices]
    this.voices = placed.flatMap((voice) => {
      const url = urls.get(voice.part.recording)
      if (!url) return []
      const at = before.findIndex(({ audio }) => audio.src === url)
      const audio = at < 0 ? new Audio(url) : before.splice(at, 1)[0]!.audio
      audio.preload = 'auto'
      return [{ ...voice, audio }]
    })
    before.forEach(({ audio }) => audio.pause())
    this.mix()
  }

  setVolume(volume: number) {
    this.volume = volume
    this.mix()
  }

  private get intro() {
    return this.timeline.intro ?? 0
  }

  /** Seconds in the finished clip. */
  get clipTime() {
    return this.lead ?? toClip(this.timeline, this.time)
  }

  seek = (time: number) => {
    this.until = null
    this.jump(time)
  }

  private jump(time: number) {
    const waited = this.lead !== null
    this.lead = null
    this.time = Math.max(0, time)
    if (this.video) this.video.currentTime = this.time
    if (waited && this.playing) void this.video?.play().catch(() => this.pause())
    this.mix()
    this.notify()
  }

  /** A video that has just loaded stands at its own start. An introduction stays as it is. */
  restore = () => {
    if (this.video) this.video.currentTime = this.time
    this.notify()
  }

  /** Play from one moment of the finished clip to another, and stop there. */
  playPart = (from: number, to: number) => {
    this.pause()
    this.seekClip(from)
    this.until = to
    this.play()
  }

  /** Go to a moment of the finished clip, which can be in the introduction. */
  seekClip = (time: number) => {
    if (time >= this.intro) return this.seek(toSource(this.timeline, time))
    this.video?.pause()
    this.seekIntro(Math.max(0, time))
  }

  private seekIntro(lead: number) {
    this.until = null
    this.lead = lead
    this.showStart()
    this.mix()
    this.notify()
  }

  private showStart() {
    this.time = this.timeline.start
    if (this.video) this.video.currentTime = this.time
  }

  /** The start of the finished clip. */
  rewind = () => this.seekClip(0)

  /** A little forward or back, through the introduction as well. */
  step = (seconds: number) => {
    const target = this.clipTime + seconds
    const intoIntro = this.time >= this.timeline.start && target < this.intro
    if (this.lead !== null || intoIntro) this.seekClip(target)
    else this.seek(this.time + seconds)
  }

  toggle = () => (this.playing ? this.pause() : this.play())

  play = ({ silent = false } = {}) => {
    if (!this.video) return
    if (Math.abs(this.time - this.timeline.end) < END_MARGIN_S && this.until === null) {
      this.rewind()
    }
    if (this.lead === null) void this.video.play().catch(() => this.pause())
    this.silent = silent
    this.playing = true
    this.frameAt = performance.now()
    this.mix()
    this.notify()
    this.request = requestAnimationFrame(this.tick)
  }

  pause = () => {
    cancelAnimationFrame(this.request)
    this.video?.pause()
    this.playing = false
    this.until = null
    this.silent = false
    this.mix()
    this.notify()
  }

  /** Every sound at its place and as loud as in the export. */
  private mix() {
    const volume = this.silent ? 0 : this.volume
    const { start, end } = this.timeline
    // Someone can also listen to what is around the clip, which has no voice.
    const inside = this.lead !== null || (this.time >= start && this.time < end)
    const now = this.clipTime
    if (this.video) {
      this.video.volume = inside ? volume * gainAt(commentsOf(this.voices), now) : volume
    }
    for (const { audio, ...voice } of this.voices) {
      audio.volume = volume
      if (!this.playing || !inside || now < voice.start || now >= voice.end) {
        if (!audio.paused) audio.pause()
        continue
      }
      const place = now - voice.start
      // Not while it still has to load, or it would never start.
      const ready = audio.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA && !audio.seeking
      const drifted = ready && Math.abs(audio.currentTime - place) > DRIFT_S
      if (audio.paused || drifted) audio.currentTime = place
      // One that cannot play leaves the rest of the preview alone.
      if (audio.paused) void audio.play().catch(() => undefined)
    }
  }

  /** The introduction goes on by the clock, and its sound follows. */
  private goOn(now: number) {
    const lead = this.lead! + (now - this.frameAt) / 1000
    if (this.until !== null && this.until < this.intro && lead >= this.until) {
      this.lead = this.until
      this.pause()
    } else if (lead < this.intro) {
      this.lead = lead
      this.notify()
    } else {
      this.jump(this.timeline.start)
    }
  }

  private tick = () => {
    if (!this.video) return
    const now = performance.now()
    if (this.lead !== null) {
      this.goOn(now)
      if (!this.playing) return
      this.frameAt = now
      this.mix()
      this.request = requestAnimationFrame(this.tick)
      return
    }
    const before = this.time
    // Right after a seek the element can still report the old position.
    if (!this.video.seeking) this.time = this.video.currentTime
    const { cuts, end } = this.timeline
    const skip = cuts.find(
      (cut) => this.time >= cut.start_s && this.time < cut.end_s - SKIP_MARGIN_S,
    )
    if (this.until !== null && this.clipTime >= this.until) {
      this.jump(Math.min(end, toSource(this.timeline, this.until)))
      this.pause()
      // Someone who starts after the end wants to hear what comes next.
    } else if (before < end && this.time >= end) {
      this.jump(end)
      this.pause()
    } else if (this.video.ended) {
      this.pause()
    } else {
      if (skip) this.jump(skip.end_s)
      else {
        this.mix()
        this.notify()
      }
      this.request = requestAnimationFrame(this.tick)
    }
  }
}

/** Follow a value that depends on the time. Renders only when that value changes. */
export function usePlayback<T extends string | number | boolean>(
  playback: Playback,
  select: (playback: Playback) => T,
): T {
  return useSyncExternalStore(playback.subscribe, () => select(playback))
}
