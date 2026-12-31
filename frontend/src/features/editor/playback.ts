import { useSyncExternalStore } from 'react'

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
  private range = { start: 0, end: 0 }
  private video: HTMLVideoElement | null = null
  private request = 0
  private volume = 1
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

  setRange(start: number, end: number) {
    this.range = { start, end }
  }

  setVolume(volume: number) {
    this.volume = volume
    if (this.video) this.video.volume = volume
  }

  seek = (time: number) => {
    this.time = Math.max(0, time)
    if (this.video) this.video.currentTime = this.time
    this.notify()
  }

  toggle = () => (this.playing ? this.pause() : this.play())

  play = () => {
    if (!this.video) return
    if (Math.abs(this.time - this.range.end) < END_MARGIN_S) this.seek(this.range.start)
    void this.video.play().catch(() => this.pause())
    this.playing = true
    this.notify()
    this.request = requestAnimationFrame(this.tick)
  }

  pause = () => {
    cancelAnimationFrame(this.request)
    this.video?.pause()
    this.playing = false
    this.notify()
  }

  private tick = () => {
    if (!this.video) return
    const before = this.time
    // Right after a seek the element can still report the old position.
    if (!this.video.seeking) this.time = this.video.currentTime
    const { end } = this.range
    // Someone who starts after the end wants to hear what comes next.
    if (before < end && this.time >= end) {
      this.seek(end)
      this.pause()
    } else if (this.video.ended) {
      this.pause()
    } else {
      this.notify()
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
