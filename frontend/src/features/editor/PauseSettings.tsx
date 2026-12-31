import type { Clip, Pause, TranscriptWord } from '../../api/clips'
import { useI18n } from '../../i18n'
import { Choice } from './Choice'
import { Icon } from './icons'
import { byWord, keepPause, pausesIn, removedPauses, secondsOf } from './pauses'
import type { Playback } from './playback'
import { Section } from './Section'
import { textOf, type Range } from './words'

const STRENGTHS = ['keep', 'long', 'all'] as const
/** How much speech to hear before the pause, to judge the join. */
const LISTEN_FROM_S = 1.5

/** Which pauses disappear from the clip, how much shorter that makes it, and the exceptions. */
export function PauseSettings({
  clip,
  range,
  pauses,
  words,
  playback,
  onChange,
}: {
  clip: Pick<Clip, 'pauses' | 'kept_pauses' | 'word_edits'>
  range: Range
  /** Of the whole video. */
  pauses: readonly Pause[]
  words: readonly TranscriptWord[]
  playback: Playback
  onChange: (change: Partial<Pick<Clip, 'pauses' | 'kept_pauses'>>) => void
}) {
  const { t, language } = useI18n()
  const seconds = (found: readonly Pause[]) =>
    secondsOf(found).toLocaleString(language, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    })
  const choices = byWord(pausesIn(pauses, range, clip.pauses))
  const removed = removedPauses(pauses, range, clip)
  const possible = pausesIn(pauses, range, 'all')

  const summary = () => {
    if (!possible.length) return t('editor.pauses.none')
    if (clip.pauses === 'keep') return t('editor.pauses.possible', { seconds: seconds(possible) })
    if (!choices.length) return t('editor.pauses.none.long')
    return t('editor.pauses.removed', {
      count: byWord(removed).length,
      seconds: seconds(removed),
    })
  }

  return (
    <Section
      name="pauses"
      title={t('editor.pauses')}
      summary={
        removed.length
          ? t('editor.pauses.shorter', { seconds: seconds(removed) })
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
      {choices.length > 0 && (
        <ul
          aria-label={t('editor.pauses.list')}
          className="-mx-1 max-h-40 overflow-y-auto px-1 text-xs"
        >
          {choices.map(({ word, pauses: found }) => {
            const before = words.find(({ index }) => index === word - 1)
            const place = before ? textOf(before, clip.word_edits) || before.original : ''
            return (
              <li key={word} className="flex items-center gap-2">
                <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 py-1">
                  <input
                    type="checkbox"
                    className="accent-accent"
                    checked={!clip.kept_pauses.includes(word)}
                    onChange={(event) =>
                      onChange({
                        kept_pauses: keepPause(clip.kept_pauses, word, !event.target.checked),
                      })
                    }
                  />
                  <span className="min-w-0 truncate">
                    {t('editor.pauses.after', { word: place, seconds: seconds(found) })}
                  </span>
                </label>
                <button
                  type="button"
                  className="btn btn-quiet p-1!"
                  aria-label={t('editor.pauses.listen', { word: place })}
                  title={t('editor.pauses.listen', { word: place })}
                  onClick={() => {
                    playback.seek(found[0]!.start_s - LISTEN_FROM_S)
                    playback.play()
                  }}
                >
                  <Icon name="play" />
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </Section>
  )
}
