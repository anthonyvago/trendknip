import { useState } from 'react'

import type { CreateLanguage, CreationOptions, Plan, Understood } from '../../api/create'
import { Button, Dialog } from '../../components/ui'
import { useI18n } from '../../i18n'
import { VoiceDialog } from '../voices/VoiceDialog'
import { VoicePicker } from '../voices/VoicePicker'
import { PictureSources, useSourceName } from './PictureSources'
import { styleOf } from './options'
import { COUNTS, lengthsWith, type PlanPart } from './plan'

const LANGUAGES: CreateLanguage[] = ['en', 'nl']
const LOOK =
  'cursor-pointer rounded-tk border border-line bg-surface px-2 py-1 font-medium hover:border-muted'

/** Reads as a word in a sentence, and opens a list. */
function Part({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string | number
  options: { value: string | number; label: string }[]
  onChange: (value: string) => void
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={`max-w-56 [field-sizing:content] ${LOOK}`}
    >
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  )
}

/** How the app understood the prompt. Every part can be changed right there. */
export function PlanLine({
  plan,
  options,
  recommended,
  onPlan,
  onOptions,
  pictures,
  ownStories,
}: {
  plan: Plan
  options: CreationOptions
  /** The voice that fits the prompt. */
  recommended: Understood['voice'] | undefined
  onPlan: (part: PlanPart, value: Plan[PlanPart]) => void
  onOptions: (change: Partial<CreationOptions>) => void
  /** The sources that this video gets. Empty: there is none yet. */
  pictures: string[]
  /** The user writes the stories, so their number and length follow from those. */
  ownStories: boolean
}) {
  const { t } = useI18n()
  const sourceName = useSourceName()
  const [choosing, setChoosing] = useState(false)
  const [listening, setListening] = useState(false)
  const { voice, sound } = options
  const style = styleOf(plan, options.pictures)
  const speed = voice.kind === 'computer' ? voice.speed : 1

  return (
    <div
      role="group"
      aria-label={t('create.plan')}
      className="grid gap-2.5 border-l-2 border-accent pl-3 text-sm"
    >
      {!ownStories && (
        <p>
          {plan.story !== null ? (
            t('create.plan.given')
          ) : (
            <>
              <span className="text-muted">
                {t(plan.count > 1 ? 'create.plan.made_up_all' : 'create.plan.made_up')}
              </span>{' '}
              <span className="font-semibold wrap-anywhere">{plan.subject}</span>
            </>
          )}
          {plan.tone && <span className="text-muted"> · {t(`create.tone.${plan.tone}`)}</span>}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {!ownStories && (
          <>
            <Part
              label={t('create.plan.count')}
              value={plan.count}
              options={COUNTS.map((count) => ({ value: count, label: t('create.count', { count }) }))}
              onChange={(value) => onPlan('count', Number(value))}
            />
            <Part
              label={t('create.plan.seconds')}
              value={plan.seconds}
              options={lengthsWith(plan.seconds).map((seconds) => ({
                value: seconds,
                label: t('create.seconds', { seconds }),
              }))}
              onChange={(value) => onPlan('seconds', Number(value))}
            />
          </>
        )}
        <Part
          label={t('create.plan.language')}
          value={plan.language}
          options={LANGUAGES.map((value) => ({ value, label: t(`create.language.${value}`) }))}
          onChange={(value) => onPlan('language', value as CreateLanguage)}
        />
        <button
          type="button"
          onClick={() => setListening(true)}
          className={`max-w-64 truncate ${LOOK}`}
        >
          {voice.kind === 'own'
            ? t('create.voice.own')
            : voice.id
              ? t('create.voice', { name: voice.name || t('voices.system') })
              : recommended?.varied
                ? t('create.voice.varied')
                : recommended
                  ? t('create.voice.recommended', { name: recommended.name })
                  : t('create.voice.auto')}
        </button>
        <Part
          label={t('create.plan.style')}
          value={style}
          options={(['realistic', 'drawn'] as const).map((value) => ({
            value,
            label: t(`create.style.${value}`),
          }))}
          onChange={(value) => onPlan('style', value as Plan['style'])}
        />
        {pictures.length > 0 && <button
          type="button"
          aria-label={t('create.plan.pictures_name', {
            sources: pictures.map(sourceName).join(', '),
          })}
          onClick={() => setChoosing(true)}
          className={`max-w-64 truncate ${LOOK}`}
        >
          {t('create.plan.pictures', { source: sourceName(pictures[0]!) })}
          {pictures.length > 1 && ` +${pictures.length - 1}`}
        </button>}
        <Part
          label={t('create.plan.sound')}
          value={sound}
          options={(['soft', 'none'] as const).map((value) => ({
            value,
            label: t(`create.sound.${value}`),
          }))}
          onChange={(value) => onOptions({ sound: value as CreationOptions['sound'] })}
        />
      </div>
      {listening && (
        <VoiceDialog
          title={t('voices.choose')}
          onClose={() => setListening(false)}
          footer={
            <>
              <Button
                onClick={() => {
                  onOptions({ voice: { kind: 'own' } })
                  setListening(false)
                }}
              >
                {t('create.voice.own')}
              </Button>
              {(voice.kind === 'own' || voice.id) && (
                <Button
                  onClick={() => {
                    onOptions({ voice: { kind: 'computer', id: '', name: '', speed } })
                    setListening(false)
                  }}
                >
                  {t('create.voice.auto')}
                </Button>
              )}
              <Button variant="primary" onClick={() => setListening(false)}>
                {t('create.done')}
              </Button>
            </>
          }
        >
          <VoicePicker
            language={plan.language}
            value={voice.kind === 'computer' ? voice.id || (recommended?.id ?? null) : null}
            recommended={recommended?.id}
            onChange={({ id, name }) => onOptions({ voice: { kind: 'computer', id, name, speed } })}
          />
        </VoiceDialog>
      )}
      {choosing && (
        <Dialog
          title={t('create.pictures.title')}
          onClose={() => setChoosing(false)}
          footer={
            <Button variant="primary" onClick={() => setChoosing(false)}>
              {t('create.done')}
            </Button>
          }
        >
          <p className="text-muted">
            {t(plan.style === 'realistic' ? 'create.real.intro' : 'create.pictures.intro')}
          </p>
          <PictureSources
            real={plan.style === 'realistic'}
            value={pictures}
            onChange={(value) => onOptions({ pictures: value })}
          />
        </Dialog>
      )}
    </div>
  )
}
