import { useState } from 'react'

import { useMyLooks } from '../../api/inspiration'
import {
  CAPTION_PLACES,
  LIGHTS,
  MOODS,
  PLACES,
  TONES,
  WEATHERS,
  type Look,
} from '../../api/look'
import { Button, Dialog, ErrorNote, Field, Select, TextInput } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { More } from '../settings/fields'
import { MAX_ACCENTS, MAX_PLACES } from './characters'
import { ColourField } from './ColourField'

const ROLES = ['sky', 'horizon', 'ground', 'light'] as const
const HEIGHTS = ['low', 'normal', 'high'] as const
const DISTANCES = ['near', 'normal', 'far'] as const
/** Of the camera, as the user sees it. */
const PACES = [0.7, 1, 1.4]
const nearest = (pace: number) =>
  PACES.reduce((best, other) => (Math.abs(other - pace) < Math.abs(best - pace) ? other : best))
const SHOTS = [2, 3, 4, 6, 8]

function Choice<T extends string>({
  label,
  value,
  options,
  text,
  none,
  onChange,
}: {
  label: string
  value: T | null
  options: readonly T[]
  text: (option: T) => MessageKey
  /** Text for no choice, when that is possible. */
  none?: MessageKey
  onChange: (value: T | null) => void
}) {
  const { t } = useI18n()
  return (
    <Field label={label}>
      {(props) => (
        <Select
          {...props}
          value={value ?? ''}
          onChange={(event) => onChange((event.target.value || null) as T | null)}
        >
          {none && <option value="">{t(none)}</option>}
          {options.map((option) => (
            <option key={option} value={option}>
              {t(text(option))}
            </option>
          ))}
        </Select>
      )}
    </Field>
  )
}

/** Every part of a look. */
export function LookEditor({
  look,
  onDone,
  onClose,
}: {
  look: Look
  onDone: (look: Look) => void
  onClose: () => void
}) {
  const { t } = useI18n()
  const [draft, setDraft] = useState(look)
  const { save } = useMyLooks()
  const { palette, camera, places } = draft
  const change = (part: Partial<Look>) => setDraft({ ...draft, ...part })
  const setAccents = (accents: string[]) => change({ palette: { ...palette, accents } })
  const named = { ...draft, name: draft.name.trim() || t('create.look.unnamed') }

  return (
    <Dialog
      wide
      title={t('create.look.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button
            busy={save.isPending}
            onClick={() => save.mutate(named, { onSuccess: (saved) => onDone(saved) })}
          >
            {t('create.look.save')}
          </Button>
          <Button variant="primary" onClick={() => onDone(named)}>
            {t('create.look.use')}
          </Button>
        </>
      }
    >
      <Field label={t('create.look.name')}>
        {(props) => (
          <TextInput
            {...props}
            maxLength={60}
            value={draft.name}
            onChange={(event) => change({ name: event.target.value })}
          />
        )}
      </Field>
      <fieldset className="grid gap-3">
        <legend className="mb-2 font-medium">{t('create.look.colours')}</legend>
        <div className="grid gap-3 sm:grid-cols-4">
          {ROLES.map((role) => (
            <ColourField
              key={role}
              label={t(`create.look.${role}`)}
              value={palette[role]}
              onChange={(colour) => change({ palette: { ...palette, [role]: colour } })}
            />
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {palette.accents.map((accent, index) => (
            <ColourField
              key={index}
              label={t('create.look.accent', { number: index + 1 })}
              value={accent}
              onChange={(colour) =>
                setAccents(palette.accents.map((old, place) => (place === index ? colour : old)))
              }
            />
          ))}
          {palette.accents.length < MAX_ACCENTS && (
            <Button onClick={() => setAccents([...palette.accents, '#d08a2f'])}>
              {t('create.look.accent.add')}
            </Button>
          )}
          {palette.accents.length > 1 && (
            <Button variant="quiet" onClick={() => setAccents(palette.accents.slice(0, -1))}>
              {t('create.look.accent.remove')}
            </Button>
          )}
        </div>
      </fieldset>
      <div className="grid gap-4 sm:grid-cols-2">
        <Choice
          label={t('create.look.time')}
          value={draft.light}
          options={LIGHTS}
          text={(value) => `create.light.${value}`}
          onChange={(light) => light && change({ light })}
        />
        <Choice
          label={t('create.look.weather')}
          value={draft.weather}
          options={WEATHERS}
          text={(value) => `create.weather.${value}`}
          onChange={(weather) => weather && change({ weather })}
        />
        <Choice
          label={t('create.look.mood')}
          value={draft.mood}
          options={MOODS}
          text={(value) => `create.mood.${value}`}
          onChange={(mood) => mood && change({ mood })}
        />
        <Choice
          label={t('create.look.tone')}
          value={draft.tone}
          options={TONES}
          text={(value) => `create.look_tone.${value}`}
          none="create.look.by_story"
          onChange={(tone) => change({ tone })}
        />
      </div>
      <fieldset>
        <legend className="mb-2 font-medium">{t('create.look.places')}</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {PLACES.map((place) => (
            <label key={place} className="flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={places.includes(place)}
                disabled={!places.includes(place) && places.length >= MAX_PLACES}
                onChange={(event) =>
                  change({
                    places: event.target.checked
                      ? [...places, place]
                      : places.filter((other) => other !== place),
                  })
                }
                className="size-4 accent-accent"
              />
              {t(`create.place.${place}`)}
            </label>
          ))}
        </div>
      </fieldset>
      <More label={t('create.look.more')}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Choice
            label={t('create.look.height')}
            value={camera.height}
            options={HEIGHTS}
            text={(value) => `create.height.${value}`}
            onChange={(height) => height && change({ camera: { ...camera, height } })}
          />
          <Choice
            label={t('create.look.distance')}
            value={camera.distance}
            options={DISTANCES}
            text={(value) => `create.distance.${value}`}
            onChange={(distance) => distance && change({ camera: { ...camera, distance } })}
          />
          <Field label={t('create.look.pace')}>
            {(props) => (
              <Select
                {...props}
                value={nearest(camera.pace)}
                onChange={(event) =>
                  change({ camera: { ...camera, pace: Number(event.target.value) } })
                }
              >
                {(['slow', 'normal', 'fast'] as const).map((pace, index) => (
                  <option key={pace} value={PACES[index]}>
                    {t(`create.pace.${pace}`)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t('create.look.shot')}>
            {(props) => (
              <Select
                {...props}
                value={draft.shot_s ?? ''}
                onChange={(event) =>
                  change({ shot_s: event.target.value ? Number(event.target.value) : null })
                }
              >
                <option value="">{t('create.look.by_story')}</option>
                {[...new Set([...SHOTS, ...(draft.shot_s ? [draft.shot_s] : [])])]
                  .sort((a, b) => a - b)
                  .map((seconds) => (
                    <option key={seconds} value={seconds}>
                      {t('create.look.shot.seconds', { seconds })}
                    </option>
                  ))}
              </Select>
            )}
          </Field>
          <Choice
            label={t('create.look.captions')}
            value={draft.captions}
            options={CAPTION_PLACES}
            text={(value) => `create.captions.${value}`}
            none="create.look.by_settings"
            onChange={(captions) => change({ captions })}
          />
        </div>
        <Field label={t('create.look.words')} help={t('create.look.words.help')}>
          {(props) => (
            <textarea
              {...props}
              rows={2}
              maxLength={400}
              value={draft.words}
              onChange={(event) => change({ words: event.target.value })}
              className="input resize-y"
            />
          )}
        </Field>
      </More>
      <ErrorNote error={save.error} />
    </Dialog>
  )
}
