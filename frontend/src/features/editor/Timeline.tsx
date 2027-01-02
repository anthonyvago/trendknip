import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
} from 'react'

import type { TranscriptWord } from '../../api/clips'
import { formatDuration } from '../../app/format'
import { useI18n } from '../../i18n'
import type { Playback } from './playback'
import { lengthOf, type Cut } from './clipTime'
import { moveEdge, nearestWord, type Range } from './words'

/** Room on both sides, so a clip can also be made longer. */
const MARGIN_S = 12
const KEYS: Record<string, number> = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }

type Edge = 'start' | 'end'
const EDGES: Edge[] = ['start', 'end']

/** The spoken words around the clip, with a handle on each side that snaps to them. */
export function Timeline({
  playback,
  words,
  range,
  start,
  end,
  duration,
  cutsIn,
  intro = 0,
  lane,
  onTrim,
}: {
  playback: Playback
  words: readonly TranscriptWord[]
  range: Range
  start: number
  end: number
  /** Of the whole video. */
  duration: number
  /** The pauses that disappear from the clip with this range. */
  cutsIn: (range: Range) => readonly Cut[]
  /** Length of the introduction, which counts as part of the clip. */
  intro?: number
  /** A row below the words that shows the same stretch of time. */
  lane?: (from: number, span: number) => ReactNode
  onTrim: (range: Range) => void
}) {
  const { t } = useI18n()
  const track = useRef<HTMLDivElement>(null)
  const playhead = useRef<HTMLDivElement>(null)
  const [draft, setDraft] = useState<{ edge: Edge; word: TranscriptWord } | null>(null)

  const from = Math.max(0, start - MARGIN_S)
  const span = Math.max(1, Math.min(duration, end + MARGIN_S) - from)
  const shown = {
    start: draft?.edge === 'start' ? draft.word.start : start,
    end: draft?.edge === 'end' ? draft.word.end : end,
  }
  const cuts = cutsIn(draft ? moveEdge(range, draft.edge, draft.word.index) : range)
  const percent = (time: number) => `${Math.min(100, Math.max(0, ((time - from) / span) * 100))}%`

  useEffect(() => {
    const move = () => {
      if (!playhead.current) return
      const part = (playback.time - from) / span
      playhead.current.style.left = `${part * 100}%`
      playhead.current.hidden = part < 0 || part > 1
    }
    move()
    return playback.subscribe(move)
  }, [playback, from, span])

  const timeAt = (event: PointerEvent) => {
    const { left, width } = track.current!.getBoundingClientRect()
    return from + Math.min(1, Math.max(0, (event.clientX - left) / width)) * span
  }

  const limits = (edge: Edge) => (word: TranscriptWord) =>
    edge === 'start' ? word.index <= range.end_word : word.index >= range.start_word

  const handle = (edge: Edge) => ({
    onPointerDown: (event: PointerEvent<HTMLElement>) => {
      event.stopPropagation()
      event.currentTarget.setPointerCapture(event.pointerId)
      const index = edge === 'start' ? range.start_word : range.end_word
      const word = words.find((candidate) => candidate.index === index)
      if (word) setDraft({ edge, word })
      playback.pause()
    },
    onPointerMove: (event: PointerEvent) => {
      if (draft?.edge !== edge) return
      const word = nearestWord(words.filter(limits(edge)), edge, timeAt(event))
      if (!word || word === draft.word) return
      setDraft({ edge, word })
      playback.seek(word[edge])
    },
    onPointerUp: () => {
      if (draft) onTrim(moveEdge(range, edge, draft.word.index))
      setDraft(null)
    },
    onPointerCancel: () => setDraft(null),
    onKeyDown: (event: KeyboardEvent) => {
      const step = KEYS[event.key]
      if (!step) return
      event.preventDefault()
      const index = edge === 'start' ? range.start_word : range.end_word
      const word = words.find(
        (candidate) => candidate.index === index + step * (event.shiftKey ? 5 : 1),
      )
      if (!word || !limits(edge)(word)) return
      onTrim(moveEdge(range, edge, word.index))
      playback.seek(word[edge])
    },
  })

  return (
    <div className="grid gap-1.5">
      <div
        ref={track}
        className="relative h-12 cursor-pointer touch-none rounded-tk bg-surface"
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId)
          playback.seek(timeAt(event))
        }}
        onPointerMove={(event) => {
          if (event.buttons === 1 && !draft) playback.seek(timeAt(event))
        }}
      >
        <div
          className="absolute inset-y-0 border-y-2 border-accent bg-accent/15"
          style={{ left: percent(shown.start), right: `calc(100% - ${percent(shown.end)})` }}
        />
        {cuts.map((cut) => (
          <div
            key={cut.start_s}
            data-pause=""
            className="absolute inset-y-0.5 bg-surface bg-[repeating-linear-gradient(135deg,var(--color-line)_0_2px,transparent_2px_6px)]"
            style={{
              left: percent(cut.start_s),
              width: `calc(${percent(cut.end_s)} - ${percent(cut.start_s)})`,
            }}
          />
        ))}
        <Speech words={words} from={from} span={span} />
        <div
          ref={playhead}
          className="pointer-events-none absolute inset-y-0 w-0.5 -translate-x-1/2 bg-text"
        />
        {EDGES.filter(() => words.length > 0).map((edge) => (
          <div
            key={edge}
            role="slider"
            tabIndex={0}
            aria-label={t(edge === 'start' ? 'editor.trim.start' : 'editor.trim.end')}
            aria-valuemin={Math.round(from)}
            aria-valuemax={Math.round(from + span)}
            aria-valuenow={Math.round(shown[edge])}
            aria-valuetext={formatDuration(shown[edge])}
            // Wider than it looks, so a finger can hold it.
            className={`absolute inset-y-0 w-6 cursor-ew-resize touch-none ${edge === 'start' ? '-translate-x-full' : ''}`}
            style={{ left: percent(shown[edge]) }}
            {...handle(edge)}
          >
            <span
              className={`absolute inset-y-0 grid w-3 place-items-center bg-accent text-on-accent ${edge === 'start' ? 'right-0 rounded-l-tk' : 'left-0 rounded-r-tk'}`}
            >
              <span className="h-4 w-0.5 rounded-full bg-on-accent" />
            </span>
          </div>
        ))}
      </div>
      {lane?.(from, span)}
      <p className="flex justify-between text-xs text-muted tabular-nums">
        <span>{formatDuration(shown.start)}</span>
        <span>
          {t('editor.trim.length', {
            length: formatDuration(lengthOf({ ...shown, cuts, intro })),
          })}
        </span>
        <span>{formatDuration(shown.end)}</span>
      </p>
    </div>
  )
}

/** One bar per word. Long words stand taller, which makes pauses and pace easy to see. */
function Speech({
  words,
  from,
  span,
}: {
  words: readonly TranscriptWord[]
  from: number
  span: number
}) {
  const path = useMemo(
    () =>
      words
        .filter((word) => word.end > from && word.start < from + span)
        .map((word) => {
          const height = Math.min(1, (word.end - word.start) / 0.7) * 50 + 15
          const x = ((word.start - from) / span) * 1000
          const width = ((word.end - word.start) / span) * 1000
          return `M${x} ${50 - height / 2}h${width}v${height}h${-width}z`
        })
        .join(''),
    [words, from, span],
  )
  return (
    <svg
      viewBox="0 0 1000 100"
      preserveAspectRatio="none"
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 size-full text-muted opacity-60"
    >
      <path d={path} fill="currentColor" />
    </svg>
  )
}
