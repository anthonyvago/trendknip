import { useState, type ReactNode } from 'react'

import { mediaUrl } from '../../api/client'
import type { CreateLanguage } from '../../api/create'
import { hearStory, usePutSetFirst, useReadings, useVoices, type Voice } from '../../api/voices'
import { Button, ErrorNote, TextInput } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { Icon } from '../editor/icons'
import { playVoice, stopVoice, usePlaying } from './player'
import { DownloadAll, NoSpace, useStateText } from './SetNote'
import { groupOf, GROUPS, isOnItsWay, useFavourites, useVoiceSets } from './settings'

const NONE: Voice[] = []
const MARK = 'shrink-0 rounded-tk border px-1.5 py-0.5 text-xs'

function useDescription() {
  const { t } = useI18n()
  const word = (kind: 'style' | 'accent', text: string) => {
    const key = `voices.${kind}.${text}`
    return hasMessage(key) ? t(key) : text
  }
  /** "Warm, calm, British". */
  return ({ styles, accent, gender }: Voice) => {
    const text = [
      ...styles.slice(0, 2).map((style) => word('style', style)),
      accent && word('accent', accent),
      !styles.length && gender && t(`voices.gender.${gender}`),
    ]
      .filter(Boolean)
      .join(', ')
    return text.charAt(0).toUpperCase() + text.slice(1)
  }
}

interface Props {
  language: CreateLanguage
  value: string | null
  onChange: (voice: Voice) => void
  /** The one that fits the prompt. */
  recommended?: string
  /** The one in the video as it is. */
  now?: string
  /** What the chosen voice needs first. */
  note?: ReactNode
}

/** Every voice for a language, to hear, to find, and to choose. */
export function VoicePicker(props: Props) {
  return <List {...props} ready={null} hear={null} />
}

/** For a finished video: every voice reads the story of the user. */
export function StoryVoicePicker({
  creationId,
  videoId,
  ...props
}: Props & { creationId: string; videoId: string }) {
  const ready = useReadings(creationId, videoId).data?.ready ?? []
  return <List {...props} ready={ready} hear={(id) => hearStory(creationId, videoId, id)} />
}

function List({
  language,
  value,
  onChange,
  recommended,
  now,
  note,
  ready,
  hear,
}: Props & {
  ready: string[] | null
  hear: ((voiceId: string) => Promise<string>) | null
}) {
  const { t } = useI18n()
  const describe = useDescription()
  const playing = usePlaying()
  const { favourites, toggleFavourite } = useFavourites()
  const { data, error, isPending, refetch } = useVoices(language)
  const { sets, pendingFor } = useVoiceSets()
  const putFirst = usePutSetFirst()
  const stateText = useStateText()
  const [search, setSearch] = useState('')
  const [problem, setProblem] = useState<unknown>(null)
  const voices = data ?? NONE

  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  const shown = voices.filter((voice) => {
    const gender = voice.gender && t(`voices.gender.${voice.gender}`)
    // "man" is in "woman", so a word counts from its start.
    const found = `${voice.name} ${describe(voice)} ${gender}`.toLowerCase().split(/[\s,]+/)
    return words.every((word) => found.some((part) => part.startsWith(word)))
  })
  const first = [now, recommended]
  const groups = GROUPS.map((group) => ({
    group,
    voices: shown
      .filter((voice) => groupOf(voice, first, favourites) === group)
      .sort((a, b) => (group === 'now' ? first.indexOf(a.id) - first.indexOf(b.id) : 0)),
  })).filter((group) => group.voices.length > 0)

  const play = (voice: Voice) => {
    setProblem(null)
    if (playing === voice.id) return stopVoice()
    const canRead = hear && (ready?.includes(voice.id) || !pendingFor(voice.id))
    playVoice(voice.id, () => (canRead ? hear(voice.id) : mediaUrl(voice.sample_url))).catch(
      setProblem,
    )
  }

  const choose = (voice: Voice) => {
    const set = pendingFor(voice.id)
    if (set && isOnItsWay(set)) putFirst.mutate([set.id])
    onChange(voice)
  }

  return (
    <div className="grid grid-cols-1 gap-3">
      <p className="text-sm text-muted">{t(hear ? 'voices.intro.story' : 'voices.intro')}</p>
      <TextInput
        type="search"
        aria-label={t('voices.search')}
        placeholder={t('voices.search')}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      <ErrorNote error={problem ?? error}>
        {error !== null && (
          <Button onClick={() => void refetch()}>{t('create.writer.again')}</Button>
        )}
      </ErrorNote>
      <div
        role="radiogroup"
        aria-label={t('voices')}
        // Shorter with a note below, so the button that goes with it stays in view.
        className={`grid content-start gap-3 overflow-y-auto pr-1 ${note ? 'max-h-[30vh]' : 'max-h-[min(22rem,45vh)]'}`}
      >
        {groups.map(({ group, voices: some }) => (
          <section key={group} aria-label={t(`voices.group.${group}`)} className="grid gap-0.5">
            <h3 className="px-2 text-xs font-medium text-muted">{t(`voices.group.${group}`)}</h3>
            <ul className="grid gap-0.5">
              {some.map((voice) => {
                const { id, name } = voice
                const favourite = favourites.includes(id)
                const pending = pendingFor(id)
                return (
                  <li
                    key={id}
                    className={`flex flex-wrap items-center gap-x-2 rounded-tk border px-2 py-0.5 ${
                      id === value ? 'border-accent' : 'border-transparent hover:border-line'
                    }`}
                  >
                    <Button
                      variant="quiet"
                      className="size-9 shrink-0 p-0!"
                      aria-label={t(playing === id ? 'create.listen.stop' : 'create.listen.name', {
                        name,
                      })}
                      onClick={() => play(voice)}
                    >
                      <Icon name={playing === id ? 'pause' : 'play'} />
                    </Button>
                    <label className="flex min-w-32 flex-1 cursor-pointer items-center gap-2.5 py-1">
                      <input
                        type="radio"
                        name={`voice-${language}`}
                        checked={id === value}
                        onChange={() => choose(voice)}
                        onKeyDown={(event) => {
                          // The arrows choose; the space bar lets the chosen one speak.
                          if (event.key !== ' ' || id !== value) return
                          event.preventDefault()
                          play(voice)
                        }}
                        className="shrink-0 accent-accent"
                      />
                      <span className="grid min-w-0">
                        <span className="truncate text-sm font-medium">{name}</span>
                        <span className="truncate text-xs text-muted">{describe(voice)}</span>
                      </span>
                    </label>
                    {id === now && <span className={`${MARK} border-line`}>{t('voices.in_use')}</span>}
                    {id === recommended && (
                      <span className={`${MARK} border-accent`}>{t('voices.recommended')}</span>
                    )}
                    {ready?.includes(id) ? (
                      <span className="shrink-0 text-xs text-muted">{t('voices.ready')}</span>
                    ) : (
                      pending && (
                        <span className="shrink-0 text-xs text-muted tabular-nums">
                          {stateText(pending)}
                        </span>
                      )
                    )}
                    <Button
                      variant="quiet"
                      className="size-9 shrink-0 p-0! text-base"
                      aria-pressed={favourite}
                      aria-label={t('voices.favourite', { name })}
                      onClick={() => toggleFavourite(id)}
                    >
                      {favourite ? '★' : '☆'}
                    </Button>
                  </li>
                )
              })}
            </ul>
          </section>
        ))}
        {!isPending && !error && !shown.length && (
          <p role="status" className="px-2 text-sm text-muted">
            {t('voices.nothing')}
          </p>
        )}
      </div>
      {note ?? (
        <>
          <NoSpace sets={sets} />
          <DownloadAll />
        </>
      )}
    </div>
  )
}
