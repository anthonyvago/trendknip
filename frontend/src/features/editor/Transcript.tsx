import {
  memo,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
} from 'react'

import type { Clip, TranscriptWord } from '../../api/clips'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { usePlayback, type Playback } from './playback'
import { correctWord, paragraphs, textOf, wordAt, type Range } from './words'

const STEPS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -8, ArrowDown: 8 }

type WordEdits = Clip['word_edits']

/** The text around the clip. A click goes to a word; the buttons below act on it. */
export const Transcript = memo(function Transcript({
  playback,
  words,
  range,
  edits,
  onEdits,
  onEdge,
  note,
  goTo = null,
  free = false,
}: {
  playback: Playback
  words: readonly TranscriptWord[]
  range: Range
  edits: WordEdits
  /** Without this the words cannot be corrected. */
  onEdits?: (
    edits: WordEdits,
    made: { index: number; before: string; after: string },
  ) => void
  /** The clip starts or ends at the word with this index. */
  onEdge: (edge: 'start' | 'end', index: number) => void
  /** Something about the last correction. */
  note?: ReactNode
  /** Choose the word at this position and show it. A new object every time. */
  goTo?: { position: number } | null
  /** An edge may also go past the other one. */
  free?: boolean
}) {
  const { t } = useI18n()
  const text = useRef<HTMLDivElement>(null)
  /** Positions in `words`. */
  const [selected, setSelected] = useState<number | null>(null)
  const [editing, setEditing] = useState<number | null>(null)
  const pieces = useMemo(() => paragraphs(words), [words])
  const first = words.findIndex((word) => word.index === range.start_word)
  const focusable = selected ?? Math.max(0, first)
  const word = selected === null ? undefined : words[selected]

  useFollowSpeech(text, playback, words)

  const select = (position: number, focus = false) => {
    const next = words[position]
    if (!next) return
    setSelected(position)
    playback.seek(next.start)
    if (focus) text.current?.querySelector<HTMLElement>(`[data-at="${position}"]`)?.focus()
  }

  const go = useRef(select)
  useEffect(() => {
    go.current = select
  })
  useEffect(() => {
    if (!goTo) return
    go.current(goTo.position)
    text.current
      ?.querySelector(`[data-at="${goTo.position}"]`)
      ?.scrollIntoView({ block: 'center' })
  }, [goTo])

  const finishEditing = (value: string | null, step = 0) => {
    if (editing === null) return
    const current = words[editing]!
    if (value !== null && value.trim() !== textOf(current, edits)) {
      onEdits?.(correctWord(edits, current, value), {
        index: current.index,
        before: textOf(current, edits),
        after: value.trim(),
      })
    }
    const next = editing + step
    if (step && words[next]) {
      select(next)
      setEditing(next)
      return
    }
    setEditing(null)
    // Give the keyboard its place back, once the word is a button again.
    if (value === null || step === 0) {
      requestAnimationFrame(() =>
        text.current?.querySelector<HTMLElement>(`[data-at="${editing}"]`)?.focus(),
      )
    }
  }

  const positionOf = (event: MouseEvent | KeyboardEvent) => {
    const at = (event.target as HTMLElement).closest<HTMLElement>('[data-at]')?.dataset.at
    return at === undefined ? null : Number(at)
  }

  return (
    <section className="flex min-h-56 flex-1 flex-col max-[44rem]:h-72 max-[44rem]:flex-none" aria-labelledby="transcript-title">
      <h2 id="transcript-title" className="px-4 pt-3 pb-2 text-sm font-semibold">
        {t('editor.transcript')}
      </h2>
      <div
        ref={text}
        data-uses-arrows=""
        className="relative min-h-0 flex-1 overflow-y-auto px-4 text-sm leading-7"
        onClick={(event) => {
          const position = positionOf(event)
          if (position !== null) select(position)
        }}
        onDoubleClick={(event) => onEdits && setEditing(positionOf(event))}
        onKeyDown={(event) => {
          const position = positionOf(event)
          if (position === null) return
          const step = STEPS[event.key]
          if (step) {
            event.preventDefault()
            select(Math.min(words.length - 1, Math.max(0, position + step)), true)
          } else if (onEdits && (event.key === 'Enter' || event.key === 'F2')) {
            event.preventDefault()
            setSelected(position)
            setEditing(position)
          }
        }}
      >
        {pieces.map((piece) => {
          const inside = (position: number | null) =>
            position !== null &&
            position >= piece.offset &&
            position < piece.offset + piece.words.length
              ? position
              : null
          return (
            <Paragraph
              key={piece.words[0]!.index}
              playback={playback}
              {...piece}
              range={range}
              edits={edits}
              selected={inside(selected)}
              focusable={inside(focusable)}
              editing={inside(editing)}
              onFinish={finishEditing}
            />
          )
        })}
      </div>
      <div className="flex flex-wrap items-center gap-1.5 px-4 py-2.5">
        {onEdits && (
          <Button disabled={!word} className="btn-small" onClick={() => setEditing(selected)}>
            {t('editor.word.correct')}
          </Button>
        )}
        <Button
          disabled={!word || (!free && word.index > range.end_word)}
          className="btn-small"
          onClick={() => onEdge('start', word!.index)}
        >
          {t('editor.word.start')}
        </Button>
        <Button
          disabled={!word || (!free && word.index < range.start_word)}
          className="btn-small"
          onClick={() => onEdge('end', word!.index)}
        >
          {t('editor.word.end')}
        </Button>
        <p role="status" className="w-full text-xs text-muted empty:hidden">
          {editing === null && note}
        </p>
        {(!word || editing !== null) && (
          <p className="w-full text-xs text-muted">
            {t(
              editing !== null
                ? 'editor.word.editing'
                : onEdits
                  ? 'editor.word.help'
                  : 'editor.own.word_help',
            )}
          </p>
        )}
      </div>
    </section>
  )
})

interface ParagraphProps {
  playback: Playback
  words: readonly TranscriptWord[]
  /** Position of the first word. */
  offset: number
  range: Range
  edits: WordEdits
  selected: number | null
  focusable: number | null
  editing: number | null
  onFinish: (text: string | null, step?: number) => void
}

/**
 * Renders again only when something in it changes. The browser skips the layout of
 * paragraphs out of sight, so hours of speech stay fast.
 */
const Paragraph = memo(
  function Paragraph({
    playback,
    words,
    offset,
    range,
    edits,
    selected,
    focusable,
    editing,
    onFinish,
  }: ParagraphProps) {
    const spoken = usePlayback(playback, ({ time }) => {
      const at = wordAt(words, time)
      return at >= 0 && time < words[at]!.end + 0.3 ? at + offset : -1
    })
    return (
      <p className="mb-2 [contain-intrinsic-size:auto_10rem] [content-visibility:auto]">
        {words.map((word, i) => {
          const position = offset + i
          if (position === editing) {
            return (
              <WordInput key={word.index} text={textOf(word, edits)} onFinish={onFinish} />
            )
          }
          const text = textOf(word, edits)
          const inside = word.index >= range.start_word && word.index <= range.end_word
          const look = [
            inside ? 'bg-accent/12 text-text' : 'text-muted',
            word.index === range.start_word ? 'border-l-2 border-accent' : '',
            word.index === range.end_word ? 'border-r-2 border-accent' : '',
            position === spoken ? 'underline decoration-2 underline-offset-4' : '',
            position === selected ? 'outline-2 -outline-offset-2 outline-accent' : '',
            word.index in edits ? 'italic' : '',
            text ? '' : 'line-through opacity-70',
          ]
          return (
            <button
              key={word.index}
              type="button"
              data-at={position}
              tabIndex={position === focusable ? 0 : -1}
              aria-pressed={position === selected}
              className={`cursor-pointer px-[0.2em] ${look.filter(Boolean).join(' ')}`}
            >
              {text || word.original}
            </button>
          )
        })}
      </p>
    )
  },
  (before, after) =>
    before.words === after.words &&
    before.offset === after.offset &&
    before.selected === after.selected &&
    before.focusable === after.focusable &&
    before.editing === after.editing &&
    // An open input must call the newest handler.
    after.editing === null &&
    edgesInside(before) === edgesInside(after) &&
    before.words.every(({ index }) => before.edits[index] === after.edits[index]),
)

/** The range as far as this piece can see it. */
function edgesInside({ words, range }: ParagraphProps): string {
  const clamp = (index: number) =>
    Math.min(words.at(-1)!.index + 1, Math.max(words[0]!.index - 1, index))
  return `${clamp(range.start_word)} ${clamp(range.end_word)}`
}

/** One word that is being corrected. `step` is where Tab wants to go. */
export function WordInput({
  text,
  onFinish,
}: {
  text: string
  onFinish: (text: string | null, step?: number) => void
}) {
  const { t } = useI18n()
  const [value, setValue] = useState(text)
  const input = useRef<HTMLInputElement>(null)
  /** Closing the input also takes its focus away, which must not count twice. */
  const finished = useRef(false)
  const finish = (result: string | null, step?: number) => {
    if (finished.current) return
    finished.current = true
    onFinish(result, step)
  }

  useEffect(() => input.current?.select(), [])

  return (
    <input
      ref={input}
      aria-label={t('editor.word.input')}
      className="mx-0.5 rounded-tk border border-accent bg-bg px-1 leading-6 text-text"
      style={{ width: `${Math.max(4, value.length + 2)}ch` }}
      value={value}
      onChange={(event) => setValue(event.target.value)}
      onClick={(event) => event.stopPropagation()}
      onBlur={() => finish(value)}
      onKeyDown={(event) => {
        event.stopPropagation()
        if (event.key === 'Enter') finish(value)
        if (event.key === 'Escape') finish(null)
        if (event.key === 'Tab') {
          event.preventDefault()
          finish(value, event.shiftKey ? -1 : 1)
        }
      }}
    />
  )
}

/** Keep the spoken word in sight while playing, unless the user is reading elsewhere. */
function useFollowSpeech(
  text: React.RefObject<HTMLDivElement | null>,
  playback: Playback,
  words: readonly TranscriptWord[],
) {
  useEffect(() => {
    let last = -1
    return playback.subscribe(() => {
      const box = text.current
      const at = wordAt(words, playback.time)
      if (!box || at === last || at < 0) return
      last = at
      if (box.matches(':hover') || box.contains(document.activeElement)) return
      const word = box.querySelector<HTMLElement>(`[data-at="${at}"]`)
      if (!word) return
      const top = word.getBoundingClientRect().top - box.getBoundingClientRect().top
      if (top < 0 || top > box.clientHeight - word.offsetHeight * 2) {
        box.scrollTop += top - box.clientHeight / 3
      }
    })
  }, [text, playback, words])
}
