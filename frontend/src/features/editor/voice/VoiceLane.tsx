import { useRef, type KeyboardEvent, type PointerEvent } from 'react'

import type { VoicePart } from '../../../api/voice'
import { formatDuration } from '../../../app/format'
import { useI18n } from '../../../i18n'
import { toSource, type Timeline } from '../clipTime'
import type { Placed } from './layout'

const STEP_S = 0.25
const KEYS: Record<string, number> = {
  ArrowLeft: -1,
  ArrowDown: -1,
  ArrowRight: 1,
  ArrowUp: 1,
}

/** The user's own voice below the words. A comment can be moved, the introduction cannot. */
export function VoiceLane({
  placed,
  timeline,
  from,
  span,
  onMove,
}: {
  placed: readonly Placed[]
  timeline: Timeline
  /** The stretch of the video that the row shows, in seconds of the source. */
  from: number
  span: number
  onMove: (part: VoicePart, at_s: number) => void
}) {
  const { t } = useI18n()
  const row = useRef<HTMLDivElement>(null)
  const drag = useRef<{ x: number; at_s: number } | null>(null)
  if (!placed.length) return null

  const move = (part: VoicePart, at_s: number) =>
    // The last moment still belongs to the clip.
    onMove(part, Math.max(timeline.start, Math.min(at_s, timeline.end - 0.01)))
  const place = (at: number, length: number) => {
    const left = Math.max(0, (at - from) / span)
    const right = Math.min(1, (at + length - from) / span)
    return {
      left: `${left * 100}%`,
      width: `${Math.max(0, right - left) * 100}%`,
    }
  }

  return (
    <div ref={row} className="relative h-5" data-voice-lane="">
      {placed.map(({ part, start, end }) => {
        const length = end - start
        if (part.place === 'before') {
          return (
            <span
              key={part.recording}
              title={t('voice.part.before')}
              className="absolute inset-y-0 rounded-tk border border-accent bg-accent/25"
              style={place(timeline.start - length, length)}
            />
          )
        }
        const at = toSource(timeline, start)
        return (
          <div
            key={part.recording}
            role="slider"
            tabIndex={0}
            aria-label={t('voice.move')}
            aria-valuemin={Math.round(timeline.start)}
            aria-valuemax={Math.round(timeline.end)}
            aria-valuenow={Math.round(at)}
            aria-valuetext={formatDuration(start)}
            className="absolute inset-y-0 min-w-2 cursor-grab touch-none rounded-tk border border-accent bg-accent/50 active:cursor-grabbing"
            style={place(at, length)}
            onPointerDown={(event: PointerEvent<HTMLElement>) => {
              event.currentTarget.setPointerCapture(event.pointerId)
              drag.current = { x: event.clientX, at_s: at }
            }}
            onPointerMove={(event: PointerEvent) => {
              if (!drag.current || !row.current) return
              const seconds = ((event.clientX - drag.current.x) / row.current.clientWidth) * span
              move(part, drag.current.at_s + seconds)
            }}
            onPointerUp={() => (drag.current = null)}
            onPointerCancel={() => (drag.current = null)}
            onKeyDown={(event: KeyboardEvent) => {
              const step = KEYS[event.key]
              if (!step) return
              event.preventDefault()
              move(part, at + step * STEP_S * (event.shiftKey ? 4 : 1))
            }}
          />
        )
      })}
    </div>
  )
}
