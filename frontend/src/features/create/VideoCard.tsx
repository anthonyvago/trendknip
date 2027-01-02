import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { mediaUrl } from '../../api/client'
import { useVideoActions, type Creation, type CreationVideo } from '../../api/create'
import { Button, ProgressBar, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { VoiceErrorNote } from '../voices/SetNote'
import { useVoiceSets } from '../voices/settings'
import { UndoVoice, VoiceChange } from '../voices/VoiceChange'
import { OwnVoice } from './OwnVoice'
import { PartPlayer } from './PartPlayer'
import { isBeingMade, progressOf, STEPS } from './progress'
import { StoryEditor } from './StoryEditor'

function useStepText() {
  const { t } = useI18n()
  const { sets } = useVoiceSets()
  return ({ status, step, step_done, step_of, waits }: CreationVideo) => {
    if (status === 'waiting' || waits || !step) return t('create.step.waiting')
    if (step === 'download' && sets.some(({ state }) => state === 'retrying')) {
      return t('voices.offline')
    }
    if (step === 'download') return t('create.step.download', { percent: step_done })
    const text = t(`create.step.${step}`)
    // Counts sentences. Writing a story and joining a video have no such parts to name.
    return step_of && (step === 'voice' || step === 'pictures')
      ? `${text} ${t('create.step.part', { number: Math.min(step_done + 1, step_of), total: step_of })}`
      : text
  }
}

/** The four steps next to each other, for a video that has the screen to itself. */
function Steps({ video }: { video: CreationVideo }) {
  const { t } = useI18n()
  const current = video.step ? STEPS.indexOf(video.step === 'download' ? 'voice' : video.step) : -1
  return (
    <ol className="flex flex-wrap gap-x-5 gap-y-1 text-[0.8125rem]">
      {STEPS.map((step, index) => (
        <li
          key={step}
          aria-current={index === current ? 'step' : undefined}
          className={index === current ? 'font-semibold' : 'text-muted'}
        >
          <span aria-hidden="true" className={index < current ? 'text-good' : ''}>
            {index < current ? '✓' : index === current ? '●' : '○'}
          </span>{' '}
          {t(`create.stage.${step}`)}
          {index < current && <span className="sr-only">, {t('projects.stage.done')}</span>}
        </li>
      ))}
    </ol>
  )
}

/** One video: it fills while it is being made. `large` when it is the only one. */
export function VideoCard({
  creation,
  video,
  large = false,
  children,
}: {
  creation: Creation
  video: CreationVideo
  large?: boolean
  /** More buttons, for the only video. */
  children?: ReactNode
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const stepText = useStepText()
  const returnState = useReturnState()
  const actions = useVideoActions(creation.id, video.id)
  const [open, setOpen] = useState<'story' | 'voice' | 'other-voice' | null>(null)
  const { story, status, preview, error_code } = video
  const active = isBeingMade(video)
  const number = t('create.video', { number: video.position })
  const name = story?.title ?? number
  const still = story?.scenes.find(({ picture }) => picture?.thumbnail_url)?.picture?.thumbnail_url
  const buttons = large
    ? 'mt-2 flex flex-wrap gap-2'
    : 'mt-auto flex flex-wrap gap-1.5 [&_.btn]:min-h-8 [&_.btn]:px-2.5 [&_.btn]:py-1 [&_.btn]:text-[0.8125rem]'

  return (
    <article
      aria-label={name}
      className={
        large
          ? 'grid grid-cols-[minmax(11rem,17rem)_minmax(0,1fr)] gap-8 max-[36rem]:grid-cols-1'
          : 'grid h-full grid-cols-[7.5rem_minmax(0,1fr)] gap-4 rounded-tk border border-line bg-surface p-3'
      }
    >
      <div
        className={`relative aspect-[9/16] self-start overflow-hidden rounded-tk ${large ? 'bg-surface' : 'bg-bg'}`}
      >
        {preview ? (
          <PartPlayer preview={preview} title={name} />
        ) : (
          still && <img src={mediaUrl(still)} alt="" className="size-full object-cover opacity-60" />
        )}
      </div>
      <div className={`flex min-w-0 flex-col ${large ? 'gap-4' : 'gap-2'}`}>
        {(story || !large) && (
          <div>
            {!large && <p className="text-xs text-muted">{number}</p>}
            {story && (
              <h3
                title={story.title}
                className={`leading-snug font-semibold wrap-anywhere ${large ? 'font-display text-xl' : 'line-clamp-3'}`}
              >
                {story.title}
              </h3>
            )}
          </div>
        )}
        {active && (
          <div className="grid max-w-md gap-1.5">
            {large && <Steps video={video} />}
            <p className="text-[0.8125rem]">{stepText(video)}</p>
            <ProgressBar value={progressOf(video)} label={name} />
          </div>
        )}
        {story &&
          (large ? (
            <p className="max-w-prose text-sm leading-relaxed wrap-anywhere">
              {story.scenes.map(({ text }) => text).join(' ')}
            </p>
          ) : (
            <p className="line-clamp-3 text-[0.8125rem] text-muted wrap-anywhere">
              {story.scenes[0]?.text}
            </p>
          ))}
        {status === 'cancelled' && (
          <p className="text-[0.8125rem] text-muted">{t('create.video.cancelled')}</p>
        )}
        {status === 'needs_voice' && (
          <p className="text-[0.8125rem]">{t('create.video.needs_voice')}</p>
        )}
        {status === 'done' && video.outdated && (
          <p className="text-[0.8125rem] text-muted">{t('create.video.outdated')}</p>
        )}
        {status === 'failed' && (
          <p role="alert" className="text-[0.8125rem] text-bad">
            {errorText(error_code ?? 'internal')}
          </p>
        )}
        <VoiceErrorNote
          error={actions.make.error ?? actions.cancel.error}
          retry={() => actions.make.mutate(undefined)}
        />
        <div className={buttons}>
          {status === 'needs_voice' && story && (
            <Button variant="primary" onClick={() => setOpen('voice')}>
              {t('create.own_voice.add')}
            </Button>
          )}
          {!active && (status === 'failed' || status === 'cancelled' || video.outdated) && (
            <Button
              variant="primary"
              busy={actions.make.isPending}
              aria-label={t('create.video.make_name', { name })}
              onClick={() => actions.make.mutate(undefined)}
            >
              {t(status === 'done' ? 'create.video.again' : 'create.video.retry')}
            </Button>
          )}
          {status === 'failed' && error_code?.startsWith('ai_') && (
            <Link to="/settings/ai" state={returnState} className="btn btn-secondary">
              {t('projects.settings')}
            </Link>
          )}
          {status === 'done' && creation.job_id && video.clip_id && (
            <Link
              to={`/projects/${creation.job_id}?clip=${video.clip_id}`}
              aria-label={t('create.video.open_name', { name })}
              className={`btn ${large && !video.outdated ? 'btn-primary' : 'btn-secondary'}`}
            >
              {t(large ? 'create.open_editor' : 'create.video.open')}
            </Link>
          )}
          {story && !active && (
            <Button
              aria-label={t('create.video.change_name', { name })}
              onClick={() => setOpen('story')}
            >
              {t('create.video.change')}
            </Button>
          )}
          {status === 'done' && (
            <Button
              aria-label={t('voices.change_name', { name })}
              onClick={() => setOpen('other-voice')}
            >
              {t('voices.change')}
            </Button>
          )}
          {status === 'done' && <UndoVoice creation={creation} video={video} />}
          {active && (
            <Button
              variant={large ? 'secondary' : 'quiet'}
              busy={actions.cancel.isPending}
              aria-label={t('create.video.cancel_name', { name })}
              onClick={() => actions.cancel.mutate(undefined)}
            >
              {t('create.cancel')}
            </Button>
          )}
          {children}
        </div>
      </div>
      {open === 'story' && story && (
        <StoryEditor video={video} story={story} actions={actions} onClose={() => setOpen(null)} />
      )}
      {open === 'other-voice' && (
        <VoiceChange creation={creation} video={video} onClose={() => setOpen(null)} />
      )}
      {open === 'voice' && story && (
        <OwnVoice story={story} voice={actions.voice} onClose={() => setOpen(null)} />
      )}
    </article>
  )
}
