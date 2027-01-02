import type { CreateLanguage } from '../../../api/create'
import { Button, Field, Select, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { createSettings } from '../../create/options'
import { PictureSources } from '../../create/PictureSources'
import { useVoices } from '../../../api/voices'
import { VoicePicker } from '../../voices/VoicePicker'
import { Group } from '../fields'
import { VoiceSets } from '../SpeechModels'
import { useSave } from '../save'

const LANGUAGES: CreateLanguage[] = ['en', 'nl']
const SPEEDS = [0.8, 0.9, 1, 1.1, 1.2, 1.3]

/** One voice for every new video, instead of the one that fits the prompt. */
function FixedVoice({
  language,
  value,
  onChange,
}: {
  language: CreateLanguage
  value: string | null
  onChange: (id: string | null) => void
}) {
  const { t } = useI18n()
  const name = useVoices(language).data?.find(({ id }) => id === value)?.name
  return (
    <details className="rounded-tk border border-line px-3 py-2">
      <summary className="cursor-pointer rounded-tk text-sm font-medium">
        {t(`create.settings.voice.${language}`)}{' '}
        <span className="font-normal text-muted">{name ?? t('create.settings.voice.fits')}</span>
      </summary>
      <div className="grid gap-3 pt-3">
        {name && (
          <div>
            <Button onClick={() => onChange(null)}>{t('create.settings.voice.reset')}</Button>
          </div>
        )}
        <VoicePicker language={language} value={value} onChange={({ id }) => onChange(id)} />
      </div>
    </details>
  )
}

/** Defaults for videos from a prompt. */
export function Create() {
  const { t, language: interfaceLanguage } = useI18n()
  const { settings, save } = useSave()
  const create = createSettings(settings)
  return (
    <>
      <Group title={t('create.settings.voice')} intro={t('create.settings.voice.intro')}>
        {LANGUAGES.map((language) => (
          <FixedVoice
            key={language}
            language={language}
            value={create.voices[language]}
            onChange={(id) => save({ create: { voices: { [language]: id } } })}
          />
        ))}
        <Field label={t('create.settings.speed')}>
          {(props) => (
            <Select
              {...props}
              className="max-w-40"
              value={create.speed}
              onChange={(event) => save({ create: { speed: Number(event.target.value) } })}
            >
              {SPEEDS.map((speed) => (
                <option key={speed} value={speed}>
                  {speed.toLocaleString(interfaceLanguage, { style: 'percent' })}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Toggle
          label={t('create.settings.own_voice')}
          help={t('create.settings.own_voice.help')}
          checked={create.own_voice}
          onChange={(own_voice) => save({ create: { own_voice } })}
        />
        <Toggle
          label={t('create.sound.soft')}
          help={t('create.settings.sound.help')}
          checked={create.sound === 'soft'}
          onChange={(on) => save({ create: { sound: on ? 'soft' : 'none' } })}
        />
      </Group>
      <Group title={t('voices.sets')} intro={t('voices.sets.intro')}>
        <Toggle
          label={t('voices.automatic')}
          help={t('voices.automatic.help')}
          checked={create.auto_voices}
          onChange={(auto_voices) => save({ create: { auto_voices } })}
        />
        <VoiceSets />
      </Group>
      <Group title={t('create.settings.pictures')} intro={t('create.pictures.intro')}>
        <PictureSources
          withSettings
          value={create.pictures}
          onChange={(pictures) => save({ create: { pictures } })}
        />
      </Group>
    </>
  )
}
