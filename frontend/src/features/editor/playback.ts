import { useSyncExternalStore } from 'react'

import type { Timeline } from './clipTime'

/** Not worth a jump. A jump can also land this much too early. */
const SKIP_MARGIN_S = 0.05
/** Close enough to the end to count as finished. */
const END_MARGIN_S = 0.05

/**
 * Time and state of the video, outside React: parts of the screen follow only what
 * they need, so a playing video does not render the whole page for every frame.
 * Times are seconds in the source video.
 */
export class Playback {
  time = 0
  playing = false
  private timeline: Timeline = { start: 0, end: 0, cuts: [] }
  private video: HTMLVideoElement | null = null
  private request = 0
  private volume = 1
  /** Where to stop when only a part is played. */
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
    video.volume = this.volume
  }

  setTimeline(timeline: Timeline) {
    this.timeline = timeline
  }

  setVolume(volume: number) {
    this.volume = volume
    if (this.video) this.video.volume = volume
  }

  seek = (time: number) => {
    this.until = null
    this.jump(time)
  }

  private jump(time: number) {
    this.time = Math.max(0, time)
    if (this.video) this.video.currentTime = this.time
    this.notify()
  }

  /** Play from one moment to another, and stop there. */
  playPart = (from: number, to: number) => {
    this.pause()
    this.seek(from)
    this.until = to
    this.play()
  }

  toggle = () => (this.playing ? this.pause() : this.play())

  play = () => {
    if (!this.video) return
    if (Math.abs(this.time - this.timeline.end) < END_MARGIN_S && this.until === null) {
      this.seek(this.timeline.start)
    }
    void this.video.play().catch(() => this.pause())
    this.playing = true
    this.notify()
    this.request = requestAnimationFrame(this.tick)
  }

  pause = () => {
    cancelAnimationFrame(this.request)
    this.video?.pause()
    this.playing = false
    this.until = null
    this.notify()
  }

  private tick = () => {
    if (!this.video) return
    const before = this.time
    // Right after a seek the element can still report the old position.
    if (!this.video.seeking) this.time = this.video.currentTime
    const { cuts } = this.timeline
    const end = this.until ?? this.timeline.end
    const skip = cuts.find(
      (cut) => this.time >= cut.start_s && this.time < cut.end_s - SKIP_MARGIN_S,
    )
    // Someone who starts after the end wants to hear what comes next.
    if (before < end && this.time >= end) {
      this.jump(end)
      this.pause()
    } else if (this.video.ended) {
      this.pause()
    } else {
      if (skip) this.jump(skip.end_s)
      else this.notify()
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
