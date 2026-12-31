import { useEffect, useState } from 'react'

import { formatDuration } from '../../app/format'
import { useI18n } from '../../i18n'
import { Icon } from './icons'
import { usePlayback, type Playback } from './playback'
import { lengthOf, toClip, type Timeline } from './clipTime'

const VOLUME_KEY = 'trendknip.volume'

function storedVolume(): number {
  const stored = Number(localStorage.getItem(VOLUME_KEY) ?? 1)
  return stored >= 0 && stored <= 1 ? stored : 1
}

export function Transport({
  playback,
  timeline,
}: {
  playback: Playback
  timeline: Timeline
}) {
  const { t } = useI18n()
  const playing = usePlayback(playback, (state) => state.playing)
  const elapsed = usePlayback(playback, ({ time }) =>
    formatDuration(Math.floor(toClip(timeline, time))),
  )
  const [volume, setVolume] = useState(storedVolume)
  const [muted, setMuted] = useState(false)
  const silent = muted || volume === 0

  useEffect(() => {
    playback.setVolume(muted ? 0 : volume)
    localStorage.setItem(VOLUME_KEY, String(volume))
  }, [playback, volume, muted])

  return (
    <div className="flex items-center gap-3 text-sm">
      <button
        type="button"
        className="btn btn-secondary size-10 shrink-0 rounded-full! p-0!"
        aria-label={t(playing ? 'editor.pause' : 'editor.play')}
        onClick={playback.toggle}
      >
        <Icon name={playing ? 'pause' : 'play'} />
      </button>
      <span className="whitespace-nowrap tabular-nums">
        {elapsed} <span className="text-muted">/ {formatDuration(lengthOf(timeline))}</span>
      </span>
      <div className="ml-auto flex min-w-0 items-center gap-1">
        <button
          type="button"
          className="btn btn-quiet p-1.5!"
          aria-label={t(silent ? 'editor.unmute' : 'editor.mute')}
          onClick={() => {
            if (volume === 0) setVolume(1)
            setMuted(!silent)
          }}
        >
          <Icon name={silent ? 'muted' : 'sound'} />
        </button>
        <input
          type="range"
          className="w-16 min-w-0 accent-accent"
          aria-label={t('editor.volume')}
          min={0}
          max={1}
          step={0.05}
          value={muted ? 0 : volume}
          onChange={(event) => {
            setVolume(event.target.valueAsNumber)
            setMuted(false)
          }}
        />
      </div>
    </div>
  )
}
