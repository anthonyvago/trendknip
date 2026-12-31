import { useCreateChoices, type CreateLanguage } from '../../../api/create'
import { Field, Select, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { ListenButton } from '../../create/ListenButton'
import { createSettings, voicesOf } from '../../create/options'
import { PictureSources } from '../../create/PictureSources'
import { Group } from '../fields'
import { useSave } from '../save'

const LANGUAGES: CreateLanguage[] = ['en', 'nl']
const SPEEDS = [0.8, 0.9, 1, 1.1, 1.2, 1.3]

/** Defaults for videos from a prompt. */
export function Create() {
  const { t, language: interfaceLanguage } = useI18n()
  const { settings, save } = useSave()
  const choices = useCreateChoices().data
  const create = createSettings(settings)
  return (
    <>
      <Group title={t('create.settings.voice')} intro={t('create.settings.voice.intro')}>
        {LANGUAGES.map((language) => {
          const voices = voicesOf(choices, language)
          const chosen = voices.find(({ id }) => id === create.voices[language]) ?? voices[0]
          return (
            <Field key={language} label={t(`create.settings.voice.${language}`)}>
              {(props) => (
                <div className="flex items-center gap-2">
                  <Select
                    {...props}
                    className="max-w-64"
                    disabled={!voices.length}
                    value={chosen?.id ?? ''}
                    onChange={(event) =>
                      save({ create: { voices: { [language]: event.target.value } } })
                    }
                  >
                    {!voices.length && <option value="">{t('create.settings.no_voice')}</option>}
                    {voices.map(({ id, name }) => (
                      <option key={id} value={id}>
                        {name}
                      </option>
                    ))}
                  </Select>
                  {chosen?.sample_url && (
                    <ListenButton name={chosen.name} url={chosen.sample_url} />
                  )}
                </div>
              )}
            </Field>
          )
        })}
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
