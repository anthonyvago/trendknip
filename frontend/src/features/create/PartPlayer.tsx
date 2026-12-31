import { useEffect, useRef, useState } from 'react'

import { mediaUrl } from '../../api/client'
import type { CreationVideo } from '../../api/create'
import { useI18n } from '../../i18n'
import { Icon } from '../editor/icons'

/** Only one of them speaks at a time. */
let playing: HTMLVideoElement | null = null

/** Plays the part of the project file that is this video. Loads nothing but the first picture before. */
export function PartPlayer({
  preview,
  title,
}: {
  preview: NonNullable<CreationVideo['preview']>
  title: string
}) {
  const { t } = useI18n()
  const { url, start_s, end_s } = preview
  const video = useRef<HTMLVideoElement>(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [progress, setProgress] = useState(0)

  useEffect(() => {
    const element = video.current
    return () => {
      if (playing === element) playing = null
    }
  }, [])

  const toggle = () => {
    const element = video.current
    if (!element) return
    if (!element.paused) return element.pause()
    if (playing !== element) playing?.pause()
    playing = element
    if (element.currentTime < start_s || element.currentTime >= end_s - 0.05) {
      element.currentTime = start_s
    }
    // Refused by the browser: the button stays as it was.
    void element.play().catch(() => undefined)
  }

  return (
    <div className="relative size-full">
      <video
        ref={video}
        src={mediaUrl(url)}
        preload="metadata"
        playsInline
        className="size-full object-cover"
        onLoadedMetadata={(event) => {
          event.currentTarget.currentTime = start_s
        }}
        onPlay={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        onTimeUpdate={({ currentTarget: element }) => {
          const { currentTime } = element
          setProgress((currentTime - start_s) / (end_s - start_s))
          if (currentTime < end_s) return
          element.pause()
          element.currentTime = start_s
        }}
      />
      <button
        type="button"
        aria-label={t(isPlaying ? 'create.pause_name' : 'create.play_name', { title })}
        onClick={toggle}
        className="absolute inset-0 grid cursor-pointer place-items-center rounded-tk"
      >
        {!isPlaying && (
          <span className="grid size-11 place-items-center rounded-full bg-bg/85">
            <Icon name="play" />
          </span>
        )}
      </button>
      <span
        aria-hidden="true"
        className="absolute bottom-0 left-0 h-1 bg-accent"
        style={{ width: `${Math.min(1, Math.max(0, progress)) * 100}%` }}
      />
    </div>
  )
}
