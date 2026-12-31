import { useState } from 'react'

import { pickFile } from '../../../api/bridge'
import type { Clip } from '../../../api/clips'
import {
  useAddRecording,
  useWriteDownAgain,
  type Recording,
  type Voice,
  type VoicePart,
} from '../../../api/voice'
import { formatDuration } from '../../../app/format'
import { Button, ErrorNote, ProgressBar } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Choice } from '../Choice'
import type { Timeline } from '../clipTime'
import type { Playback } from '../playback'
import { Section } from '../Section'
import type { Placed } from './layout'
import { RecordingPanel } from './RecordingPanel'
import { VoiceWords } from './VoiceWords'

const PLACES = ['before', 'over'] as const
const SOUND_FILES = ['mp3', 'wav', 'm4a', 'mp4', 'mov', 'webm']
/** How much of the clip to hear before a comment, to judge how it comes in. */
const LISTEN_FROM_S = 1.5

type Place = VoicePart['place']

/** Where a new recording goes. `replaces` is what it comes instead of. */
interface Target {
  place: Place
  at_s: number
  replaces?: VoicePart
}

interface Props {
  jobId: string
  clip: Pick<Clip, 'voice' | 'opening_text'>
  timeline: Timeline
  placed: readonly Placed[]
  recordings: ReadonlyMap<string, Recording>
  playback: Playback
  /** `continuous` while typing, so that is one step to undo. */
  onChange: (voice: Voice, continuous?: boolean) => void
  /** Saving a recording takes a while, so this must count with changes made meanwhile. */
  onAdd: (part: VoicePart, replaces: VoicePart | undefined) => void
}

/** The user's own voice in a clip: what is there, and adding more. */
export function VoiceSettings(props: Props) {
  const { t } = useI18n()
  const count = props.clip.voice.parts.length
  return (
    <Section
      name="voice"
      title={t('voice.title')}
      summary={count ? t('voice.summary', { count }) : t('voice.summary.none')}
    >
      <Content {...props} />
    </Section>
  )
}

/** Goes away when the section folds, and a recording that is going on with it. */
function Content({ jobId, clip, timeline, placed, recordings, playback, onChange, onAdd }: Props) {
  const { t, language } = useI18n()
  const { voice } = clip
  const [place, setPlace] = useState<Place>('before')
  const [target, setTarget] = useState<Target | null>(null)
  const [error, setError] = useState<unknown>(null)
  const add = useAddRecording(jobId)

  const intro = voice.parts.find((part) => part.place === 'before')
  const parts = [
    ...(intro ? [intro] : []),
    ...voice.parts.filter((part) => part.place === 'over').sort((a, b) => a.at_s - b.at_s),
  ]
  const script = voice.script ?? clip.opening_text ?? ''
  const seconds = (length: number) =>
    length.toLocaleString(language, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    })

  /** A new comment starts where the preview stands. */
  const here = () =>
    playback.lead === null && playback.time >= timeline.start && playback.time < timeline.end
      ? playback.time
      : timeline.start
  const wanted = (): Target =>
    place === 'before' ? { place, at_s: 0, replaces: intro } : { place, at_s: here() }

  const keep = async (sound: string | Blob, { place, at_s, replaces }: Target) => {
    setError(null)
    try {
      const { id, duration_s } = await add.mutateAsync(sound)
      onAdd({ recording: id, place, at_s, duration_s, word_edits: {} }, replaces)
    } catch (reason) {
      setError(reason)
    }
  }
  const choose = async () => {
    const goal = wanted()
    const path = await pickFile([{ name: t('voice.file.type'), extensions: SOUND_FILES }])
    if (path) await keep(path, goal)
  }
  const start = (goal: Target) => {
    setError(null)
    playback.pause()
    setTarget(goal)
  }

  const change = (part: VoicePart, fields: Partial<VoicePart>) =>
    onChange({
      ...voice,
      parts: voice.parts.map((other) => (other === part ? { ...part, ...fields } : other)),
    })

  const busy = target !== null || add.isPending

  return (
    <>
      <p className="text-xs text-muted">{t('voice.intro')}</p>
      {parts.length > 0 && (
        <ul aria-label={t('voice.list')} className="grid gap-2">
          {parts.map((part) => {
            const where = placed.find((item) => item.part === part)
            const name =
              part.place === 'before'
                ? t('voice.part.before')
                : where
                  ? t('voice.part.over', { time: formatDuration(where.start) })
                  : t('voice.part.outside')
            return (
              <Part
                key={`${part.recording}-${part.place}`}
                jobId={jobId}
                name={name}
                length={t('voice.seconds', {
                  seconds: seconds(part.duration_s),
                })}
                part={part}
                recording={recordings.get(part.recording)}
                disabled={busy}
                onListen={
                  where &&
                  (() => {
                    playback.seekClip(
                      part.place === 'before' ? 0 : Math.max(0, where.start - LISTEN_FROM_S),
                    )
                    if (!playback.playing) playback.play()
                  })
                }
                onAgain={() => start({ place: part.place, at_s: part.at_s, replaces: part })}
                onHere={part.place === 'over' ? () => change(part, { at_s: here() }) : undefined}
                onRemove={() =>
                  onChange({
                    ...voice,
                    parts: voice.parts.filter((other) => other !== part),
                  })
                }
                onReplace={(next) => onAdd(next, part)}
                onEdits={(word_edits) => change(part, { word_edits })}
              />
            )
          })}
        </ul>
      )}

      {target ? (
        <RecordingPanel
          script={script}
          onStarted={() => {
            // The clip goes along without sound, so a comment can follow the picture.
            if (target.place === 'over') {
              playback.seek(target.at_s)
              playback.play({ silent: true })
            }
          }}
          onDone={(sound) => {
            playback.pause()
            setTarget(null)
            void keep(sound, target)
          }}
          onFailed={(reason) => {
            playback.pause()
            setTarget(null)
            setError(reason)
          }}
          onCancel={() => {
            playback.pause()
            setTarget(null)
          }}
        />
      ) : add.isPending ? (
        <div role="status" className="grid gap-2 text-sm">
          <p>{t('voice.saving')}</p>
          <ProgressBar value={null} label={t('voice.saving')} />
        </div>
      ) : (
        <>
          <Choice
            label={t('voice.place')}
            value={place}
            onChange={setPlace}
            options={PLACES.map((value) => ({
              value,
              label: t(`voice.place.${value}`),
            }))}
          />
          <p className="text-xs text-muted">
            {t(place === 'before' && intro ? 'voice.place.replaces' : `voice.place.${place}.help`)}
          </p>
          <label className="grid gap-1 text-xs">
            {t('voice.script')}
            <textarea
              rows={3}
              maxLength={2000}
              className="w-full resize-y rounded-tk border border-line bg-bg px-2 py-1.5 text-sm"
              value={script}
              onChange={({ target }) => onChange({ ...voice, script: target.value }, true)}
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => start(wanted())}>{t('voice.record')}</Button>
            <Button variant="quiet" onClick={() => void choose()}>
              {t('voice.file')}
            </Button>
          </div>
          <p className="text-xs text-muted">{t('voice.consent')}</p>
        </>
      )}
      <ErrorNote error={error} />
    </>
  )
}

function Part({
  jobId,
  name,
  length,
  part,
  recording,
  disabled,
  onListen,
  onAgain,
  onHere,
  onRemove,
  onReplace,
  onEdits,
}: {
  jobId: string
  name: string
  length: string
  part: VoicePart
  recording: Recording | undefined
  disabled: boolean
  /** Missing for a comment that is not in the clip. */
  onListen: (() => void) | undefined
  onAgain: () => void
  onHere: (() => void) | undefined
  onRemove: () => void
  onReplace: (part: VoicePart) => void
  onEdits: (edits: VoicePart['word_edits']) => void
}) {
  const { t } = useI18n()
  const again = useWriteDownAgain(jobId)
  const action = (label: string, run: () => void) => (
    <Button
      variant="quiet"
      className="btn-small"
      disabled={disabled}
      aria-label={`${label}: ${name}`}
      onClick={run}
    >
      {label}
    </Button>
  )
  return (
    <li className="grid gap-1 rounded-tk border border-line p-2">
      <p className="flex justify-between gap-2 text-sm">
        <span className="font-semibold">{name}</span>
        <span className="shrink-0 text-muted tabular-nums">{length}</span>
      </p>
      {recording && recording.words.length > 0 && (
        <VoiceWords recording={recording} part={part} onEdits={onEdits} />
      )}
      {recording?.words_error && (
        <ErrorNote error={again.error ?? recording.words_error}>
          <p className="w-full text-xs text-muted">{t('voice.words.missing')}</p>
          <Button
            disabled={again.isPending}
            onClick={() =>
              again.mutate(recording.id, {
                onSuccess: ({ id }) => onReplace({ ...part, recording: id }),
              })
            }
          >
            {t('projects.retry')}
          </Button>
        </ErrorNote>
      )}
      <div className="-mx-1 flex flex-wrap">
        {onListen && action(t('voice.listen'), onListen)}
        {action(t('voice.again'), onAgain)}
        {onHere && action(t('voice.here'), onHere)}
        {action(t('voice.remove'), onRemove)}
      </div>
    </li>
  )
}
