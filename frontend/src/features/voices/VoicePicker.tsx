import { useEffect, useMemo, useState } from 'react'

import { mediaUrl } from '../../api/client'
import type { CreateLanguage } from '../../api/create'
import { useMakeSample, useVoices, type Voice, type VoiceFor } from '../../api/voices'
import { Button, ErrorNote, TextInput } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { Icon } from '../editor/icons'
import { DescribeVoice } from './DescribeVoice'
import { MadeVoices } from './MadeVoices'
import { playVoice, stopVoice, usePlaying } from './player'
import { useVoiceSettings } from './settings'
import { VoiceCount } from './VoiceCount'
import { VoiceKeys } from './VoiceKeys'

const NONE: Voice[] = []
const NO_PROMPT: VoiceFor = {}
const PAUSE_MS = 250

function useVoiceText() {
  const { t, language } = useI18n()
  const word = (kind: 'style' | 'accent', text: string) => {
    const key = `voices.${kind}.${text.toLowerCase()}`
    return hasMessage(key) ? t(key) : text
  }
  return {
    source: ({ source }: Voice) => t(`voices.source.${source}`),
    style: (text: string) => word('style', text),
    /** "Warm, young, American", or else what the service says. */
    describe: ({ styles, age, accent, description }: Voice) => {
      const text = [
        ...styles.slice(0, 2).map((style) => word('style', style)),
        age && t(`voices.age.${age}`),
        accent && word('accent', accent),
      ]
        .filter(Boolean)
        .join(', ')
      return text ? text.charAt(0).toUpperCase() + text.slice(1) : description
    },
    money: (amount: number) =>
      amount.toLocaleString(language, { style: 'currency', currency: 'USD' }),
  }
}

function Filter({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: { value: string; label: string }[]
  onChange: (value: string) => void
}) {
  if (options.length < 2 && !value) return null
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="h-9 max-w-36 cursor-pointer rounded-tk border border-line bg-bg px-2 text-[0.8125rem]"
    >
      <option value="">{label}</option>
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  )
}

/** Every voice for a language, to hear, to find, and to choose. */
export function VoicePicker({
  language,
  value,
  onChange,
  ownSentence,
  about = NO_PROMPT,
}: {
  language: CreateLanguage
  value: string | null
  onChange: (voice: Voice) => void
  /** Makes the first sentence of the user's own story, for a voice that is free. */
  ownSentence?: (voice: Voice) => Promise<string>
  /** What the voice is for, so the description that is proposed fits. */
  about?: VoiceFor
}) {
  const { t } = useI18n()
  const text = useVoiceText()
  const playing = usePlaying()
  const makeSample = useMakeSample()
  const { count, favourites, toggleFavourite } = useVoiceSettings()
  const [typed, setTyped] = useState('')
  const [search, setSearch] = useState('')
  const [gender, setGender] = useState('')
  const [style, setStyle] = useState('')
  const [source, setSource] = useState('')
  const [problem, setProblem] = useState<unknown>(null)
  useEffect(() => {
    const timer = setTimeout(() => setSearch(typed.trim()), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [typed])

  // A service can have thousands, so finding happens there and not in what is shown.
  const { data, error, isPending, refetch } = useVoices(language, count, { search, gender })
  const voices = data?.voices ?? NONE
  const human = data?.sources.filter(({ id, ready }) => id !== 'system' && ready) ?? []
  const shown = useMemo(() => {
    const found = voices.filter(
      (voice) => (!style || voice.styles.includes(style)) && (!source || voice.source === source),
    )
    const isFavourite = ({ id }: Voice) => favourites.includes(id)
    return [...found.filter(isFavourite), ...found.filter((voice) => !isFavourite(voice))]
  }, [voices, style, source, favourites])

  const toggle = (key: string, find: () => string | Promise<string>) => {
    setProblem(null)
    if (playing === key) return stopVoice()
    playVoice(key, find).catch(setProblem)
  }
  const canHear = ({ sample_url, sample_cost }: Voice) => sample_url !== null || sample_cost !== null
  const hear = (voice: Voice) =>
    toggle(voice.id, () =>
      voice.sample_url ? mediaUrl(voice.sample_url) : makeSample(voice),
    )
  const styles = [...new Set(voices.flatMap((voice) => voice.styles))].sort()
  const sources = [...new Map(voices.map((voice) => [voice.source, voice])).values()]

  return (
    <div className="grid grid-cols-1 gap-3">
      <details className="rounded-tk border border-line bg-surface px-3 py-2">
        <summary className="cursor-pointer rounded-tk text-sm font-medium">
          {t('voices.describe')}
        </summary>
        <div className="pt-3">
          <DescribeVoice language={language} about={about} onChosen={onChange} />
        </div>
      </details>
      {data && !human.length && (
        <div className="grid grid-cols-1 gap-3 rounded-tk border border-accent p-3 text-sm">
          <p>{t(voices.length || search ? 'voices.only_system' : 'voices.none')}</p>
          <VoiceKeys />
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <TextInput
          type="search"
          aria-label={t('voices.search')}
          placeholder={t('voices.search')}
          className="max-w-56 min-w-32 flex-1"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
        <Filter
          label={t('voices.gender')}
          value={gender}
          options={(['f', 'm'] as const).map((id) => ({
            value: id,
            label: t(`voices.gender.${id}`),
          }))}
          onChange={setGender}
        />
        <Filter
          label={t('voices.style')}
          value={style}
          options={styles.map((id) => ({ value: id, label: text.style(id) }))}
          onChange={setStyle}
        />
        <Filter
          label={t('voices.source')}
          value={source}
          options={sources.map((voice) => ({ value: voice.source, label: text.source(voice) }))}
          onChange={setSource}
        />
      </div>
      <ErrorNote error={problem ?? error}>
        {error !== null && (
          <Button onClick={() => void refetch()}>{t('create.writer.again')}</Button>
        )}
      </ErrorNote>
      <ul aria-label={t('voices')} className="grid max-h-80 gap-1 overflow-y-auto pr-1">
        {shown.map((voice) => {
          const { id, name, paid, sample_url, sample_cost } = voice
          const favourite = favourites.includes(id)
          const own = `own-${id}`
          const cost = !sample_url && sample_cost !== null ? text.money(sample_cost) : null
          return (
            <li
              key={id}
              className={`flex flex-wrap items-center gap-x-1 rounded-tk border px-2 py-1 [contain-intrinsic-size:auto_3rem] [content-visibility:auto] ${
                id === value ? 'border-accent' : 'border-transparent hover:border-line'
              }`}
            >
              <Button
                variant="quiet"
                className={`h-9 shrink-0 ${cost ? 'px-2 text-xs' : 'w-9 p-0!'}`}
                disabled={!canHear(voice)}
                aria-label={
                  playing === id
                    ? t('create.listen.stop', { name })
                    : cost
                      ? t('voices.listen_cost', { name, cost })
                      : t('create.listen.name', { name })
                }
                onClick={() => hear(voice)}
              >
                <Icon name={playing === id ? 'pause' : 'play'} />
                {cost && playing !== id && cost}
              </Button>
              <label className="flex min-w-32 flex-1 cursor-pointer items-center gap-2.5 py-1">
                <input
                  type="radio"
                  name={`voice-${language}`}
                  checked={id === value}
                  onChange={() => onChange(voice)}
                  onKeyDown={(event) => {
                    // The arrows choose; the space bar lets the chosen one speak, when that is free.
                    if (event.key !== ' ' || id !== value || !sample_url) return
                    event.preventDefault()
                    hear(voice)
                  }}
                  className="shrink-0 accent-accent"
                />
                <span className="grid min-w-0">
                  <span className="truncate text-sm font-medium">{name}</span>
                  <span className="truncate text-xs text-muted">{text.describe(voice)}</span>
                </span>
              </label>
              {ownSentence && !paid && (
                <Button
                  variant="quiet"
                  className="shrink-0 px-2 text-xs"
                  aria-label={t('voices.own_sentence_name', { name })}
                  onClick={() => toggle(own, () => ownSentence(voice))}
                >
                  {t(playing === own ? 'voices.stop' : 'voices.own_sentence')}
                </Button>
              )}
              <span className="shrink-0 text-xs text-muted">
                {voice.made && `${t('voices.made.one')} · `}
                {text.source(voice)} · {t(paid ? 'voices.paid' : 'voices.free')}
              </span>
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
      {!isPending && !shown.length && (voices.length > 0 || search || gender) && (
        <p role="status" className="text-sm text-muted">
          {t('voices.nothing')}
        </p>
      )}
      {human.some(({ id, plan }) => id === 'elevenlabs' && plan === 'free') && (
        <p className="text-xs text-muted">{t('voices.elevenlabs.free_plan')}</p>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <VoiceCount />
        <p className="text-xs text-muted">
          {t('voices.shown', { count: shown.length, total: data?.total ?? 0 })}
        </p>
      </div>
      <MadeVoices />
      {human.length > 0 && (
        <details>
          <summary className="w-fit cursor-pointer rounded-tk text-sm font-medium text-muted hover:text-text">
            {t('voices.more')}
          </summary>
          <div className="pt-3">
            <VoiceKeys />
          </div>
        </details>
      )}
    </div>
  )
}
