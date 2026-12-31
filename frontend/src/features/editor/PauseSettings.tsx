import { useState } from 'react'

import type { Clip, Filler, Pause, TranscriptWord } from '../../api/clips'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Choice } from './Choice'
import type { Cut } from './clipTime'
import { Icon } from './icons'
import {
  byWord,
  fillersIn,
  joinCuts,
  keepWord,
  pausesIn,
  removedFillers,
  removedPauses,
  secondsOf,
} from './pauses'
import type { Playback } from './playback'
import { Section } from './Section'
import { textOf, type Range } from './words'

const STRENGTHS = ['keep', 'long', 'all'] as const
/** How much speech to hear before the pause, to judge the join. */
const LISTEN_FROM_S = 1.5
const NOTE_SEEN = 'trendknip.editor.pauses-explained'

type Choices = Pick<Clip, 'pauses' | 'kept_pauses' | 'cut_fillers' | 'kept_fillers'>

/** Which pauses and filler words disappear, how much shorter that makes the clip, and the exceptions. */
export function PauseSettings({
  clip,
  range,
  pauses,
  fillers,
  words,
  playback,
  onChange,
  onNoteClosed,
}: {
  clip: Choices & Pick<Clip, 'word_edits'>
  range: Range
  /** Of the whole video. */
  pauses: readonly Pause[]
  fillers: readonly Filler[]
  words: readonly TranscriptWord[]
  playback: Playback
  onChange: (change: Partial<Choices>) => void
  /** Given while the note about pauses has to show. */
  onNoteClosed: (() => void) | undefined
}) {
  const { t, language } = useI18n()
  const seconds = (cuts: readonly Cut[]) =>
    secondsOf(cuts).toLocaleString(language, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    })
  const choices = byWord(pausesIn(pauses, range, clip.pauses))
  const removed = removedPauses(pauses, range, clip)
  const possible = pausesIn(pauses, range, 'all')
  const spoken = fillersIn(fillers, range)
  const all = joinCuts([...removed, ...removedFillers(fillers, range, clip)])

  const summary = () => {
    if (!possible.length) return t('editor.pauses.none')
    if (clip.pauses === 'keep') return t('editor.pauses.possible', { seconds: seconds(possible) })
    if (!choices.length) return t('editor.pauses.none.long')
    return t('editor.pauses.removed', {
      count: byWord(removed).length,
      seconds: seconds(removed),
    })
  }
  const listen = (cut: Cut) => {
    playback.seek(cut.start_s - LISTEN_FROM_S)
    playback.play()
  }

  return (
    <>
      {onNoteClosed && <Note onClose={onNoteClosed} />}
      <Section
        name="pauses"
        title={t('editor.pauses')}
        summary={
          all.length
            ? t('editor.pauses.shorter', { seconds: seconds(all) })
            : t(`editor.pauses.${clip.pauses}`)
        }
      >
        <Choice
          label={t('editor.pauses.strength')}
          value={clip.pauses}
          onChange={(strength) => onChange({ pauses: strength })}
          options={STRENGTHS.map((value) => ({ value, label: t(`editor.pauses.${value}`) }))}
        />
        <p role="status" className="text-xs text-muted">
          {summary()}
        </p>
        <CutList
          label={t('editor.pauses.list')}
          items={choices.map(({ word, pauses: found }) => {
            const before = words.find(({ index }) => index === word - 1)
            const place = before ? textOf(before, clip.word_edits) || before.original : ''
            return {
              word,
              text: t('editor.pauses.after', { word: place, seconds: seconds(found) }),
              listenLabel: t('editor.pauses.listen', { word: place }),
              cut: found[0]!,
            }
          })}
          kept={clip.kept_pauses}
          onKept={(kept_pauses) => onChange({ kept_pauses })}
          onListen={listen}
        />

        {spoken.length > 0 && (
          <label className="flex cursor-pointer items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="accent-accent"
              checked={clip.cut_fillers}
              onChange={(event) => onChange({ cut_fillers: event.target.checked })}
            />
            {t('editor.fillers.remove', { count: spoken.length })}
          </label>
        )}
        <p className="text-xs text-muted">
          {t(spoken.length ? 'editor.fillers.help' : 'editor.fillers.none')}
        </p>
        {clip.cut_fillers && (
          <CutList
            label={t('editor.fillers.list')}
            items={spoken.map((filler) => ({
              word: filler.word,
              text: t('editor.fillers.item', { word: filler.text, seconds: seconds([filler]) }),
              listenLabel: t('editor.fillers.listen', { word: filler.text }),
              cut: filler,
            }))}
            kept={clip.kept_fillers}
            onKept={(kept_fillers) => onChange({ kept_fillers })}
            onListen={listen}
          />
        )}
      </Section>
    </>
  )
}

/** What can be cut out, each with a box to keep it and a button to hear the place. */
function CutList({
  label,
  items,
  kept,
  onKept,
  onListen,
}: {
  label: string
  items: { word: number; text: string; listenLabel: string; cut: Cut }[]
  kept: readonly number[]
  onKept: (kept: number[]) => void
  onListen: (cut: Cut) => void
}) {
  if (!items.length) return null
  return (
    <ul aria-label={label} className="-mx-1 max-h-40 overflow-y-auto px-1 text-xs">
      {items.map(({ word, text, listenLabel, cut }) => (
        <li key={word} className="flex items-center gap-2">
          <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 py-1">
            <input
              type="checkbox"
              className="accent-accent"
              checked={!kept.includes(word)}
              onChange={(event) => onKept(keepWord(kept, word, !event.target.checked))}
            />
            <span className="min-w-0 truncate">{text}</span>
          </label>
          <button
            type="button"
            className="btn btn-quiet p-1!"
            aria-label={listenLabel}
            title={listenLabel}
            onClick={() => onListen(cut)}
          >
            <Icon name="play" />
          </button>
        </li>
      ))}
    </ul>
  )
}

/** Whether the user still has to hear that the app removes long pauses by itself. */
export function usePauseNote() {
  const [seen, setSeen] = useState(() => localStorage.getItem(NOTE_SEEN) !== null)
  return {
    seen,
    close: () => {
      localStorage.setItem(NOTE_SEEN, '1')
      setSeen(true)
    },
  }
}

function Note({ onClose }: { onClose: () => void }) {
  const { t } = useI18n()
  return (
    <div className="grid shrink-0 justify-items-start gap-2 border-t border-line bg-surface px-4 py-3 text-xs">
      <p>{t('editor.pauses.note')}</p>
      <Button className="btn-small" onClick={onClose}>
        {t('editor.pauses.note.close')}
      </Button>
    </div>
  )
}
