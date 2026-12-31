import { useMemo } from 'react'

import type { Clip, TitleCard, TranscriptWord } from '../../api/clips'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import type { TimedWord } from './captions/layout'
import type { Timeline } from './clipTime'
import { Icon } from './icons'
import { heardFirst, partOf, repeatsCaptions } from './opening'
import type { Playback } from './playback'
import { Section } from './Section'
import { textOf } from './words'

/** How many words of a better start to show. */
const PREVIEW_WORDS = 8

/** What a viewer hears and sees first, whether that is strong, and where the clip ends. */
export function OpeningCheck({
  clip,
  isSaved,
  words,
  spoken,
  timeline,
  playback,
  onStart,
  onEnd,
  onTitleCard,
}: {
  clip: Clip
  /** The judgement of the backend is about the saved start. */
  isSaved: boolean
  words: readonly TranscriptWord[]
  /** In the time of the clip. */
  spoken: readonly TimedWord[]
  timeline: Timeline
  playback: Playback
  onStart: (word: number) => void
  onEnd: (word: number) => void
  onTitleCard: (card: TitleCard) => void
}) {
  const { t } = useI18n()
  const heard = heardFirst(spoken)
    .map(({ text }) => text)
    .join(' ')
  const weak = isSaved ? clip.opening.warnings[0] : undefined
  const better = weak && isBetween(clip.opening.better_start_word, clip) ? clip.opening.better_start_word : null
  const betterText = useMemo(() => {
    if (better === null) return ''
    const at = words.findIndex(({ index }) => index === better)
    return words
      .slice(at, at + PREVIEW_WORDS)
      .map((word) => textOf(word, clip.word_edits))
      .join(' ')
      .replace(/[.,;:!?…]+$/, '')
  }, [better, words, clip.word_edits])

  const point = clip.payoff_word
  const missesPoint = point !== null && clip.end_word < point && clip.start_word < point
  const shown = clip.title_card.show !== 'never' && clip.title_card.text === clip.opening_text
  const repeats = repeatsCaptions(clip.opening_text, spoken)
  const listen = (which: 'first' | 'last') => playback.playPart(...partOf(timeline, which))

  return (
    <Section
      name="opening"
      title={t('editor.opening')}
      summary={t(
        weak ? 'editor.opening.weak' : missesPoint ? 'editor.opening.no_point' : 'editor.opening.fine',
      )}
      startsOpen
    >
      <blockquote className="text-sm" aria-label={t('editor.opening.heard')}>
        {heard ? `“${heard}”` : <span className="text-muted">{t('editor.opening.nothing')}</span>}
      </blockquote>
      <p role="status" className="text-xs text-muted">
        {t(weak ? `editor.opening.${weak}` : 'editor.opening.no_problem')}
      </p>
      {better !== null && (
        <div className="grid justify-items-start gap-1">
          <Button className="btn-small" onClick={() => onStart(better)}>
            {t('editor.opening.better')}
          </Button>
          <p className="text-xs text-muted">{t('editor.opening.then', { text: betterText })}</p>
        </div>
      )}
      {missesPoint && (
        <div className="grid justify-items-start gap-1">
          <p className="text-xs text-muted">{t('editor.opening.misses_point')}</p>
          <Button className="btn-small" onClick={() => onEnd(point)}>
            {t('editor.opening.to_point')}
          </Button>
        </div>
      )}
      <div className="flex flex-wrap gap-1.5">
        <Button className="btn-small" aria-label={t('editor.opening.play_first.label')} onClick={() => listen('first')}>
          <Icon name="play" className="size-4" /> {t('editor.opening.play_first')}
        </Button>
        <Button className="btn-small" aria-label={t('editor.opening.play_last.label')} onClick={() => listen('last')}>
          <Icon name="play" className="size-4" /> {t('editor.opening.play_last')}
        </Button>
      </div>
      {clip.opening_text && (
        <div className="grid justify-items-start gap-1 text-xs">
          <p>
            <span className="text-muted">{t('editor.opening.text')}</span> “{clip.opening_text}”
          </p>
          {repeats && !shown && <p className="text-muted">{t('editor.opening.repeats')}</p>}
          <Button
            className="btn-small"
            aria-pressed={shown}
            onClick={() =>
              onTitleCard(
                shown ? { show: 'never', text: null } : { show: 'start', text: clip.opening_text },
              )
            }
          >
            {t(shown ? 'editor.opening.hide_text' : 'editor.opening.show_text')}
          </Button>
        </div>
      )}
    </Section>
  )
}

const isBetween = (word: number | null, clip: Clip): word is number =>
  word !== null && word !== clip.start_word && word < clip.end_word
