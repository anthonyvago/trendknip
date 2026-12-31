import { useQuery } from '@tanstack/react-query'
import { useMemo } from 'react'

import { getSystem } from '../../../api/system'
import { Field, Select, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Group } from '../fields'
import { useSave } from '../save'
import { FaceModels, SpeechModels } from '../SpeechModels'

/** The larger languages the speech models know. */
const LANGUAGES = (
  'nl en de fr es it pt pl tr ar uk ru sv da no fi cs sk hu ro el bg hr sr he fa hi ur bn id ms ' +
  'vi th ja ko zh'
).split(' ')

export function Transcription() {
  const { t, language } = useI18n()
  const { settings, save } = useSave()
  const { whisper } = settings
  const system = useQuery({ queryKey: ['system'], queryFn: getSystem, staleTime: Infinity }).data
  const languages = useMemo(() => {
    const names = new Intl.DisplayNames([language], { type: 'language' })
    return LANGUAGES.map((code) => ({ code, name: names.of(code) ?? code })).sort((a, b) =>
      a.name.localeCompare(b.name, language),
    )
  }, [language])

  return (
    <>
      <Group title={t('settings.model.label')} intro={t('settings.model.intro')}>
        <SpeechModels />
      </Group>
      <Group title={t('settings.speech.language')}>
        <Field
          label={t('settings.speech.language.label')}
          help={t('settings.speech.language.help')}
        >
          {(props) => (
            <Select
              {...props}
              className="max-w-72"
              value={whisper.language}
              onChange={(event) => save({ whisper: { language: event.target.value } })}
            >
              <option value="">{t('settings.speech.language.auto')}</option>
              {languages.map(({ code, name }) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </Group>
      <Group title={t('settings.speech.speed')}>
        {system && system.accel !== 'cpu' ? (
          <Toggle
            label={t('settings.speech.gpu')}
            help={
              system.accel === 'mps'
                ? t('settings.speech.gpu.mac')
                : t('settings.speech.gpu.help', { name: system.gpu_name ?? 'NVIDIA' })
            }
            checked={whisper.use_gpu}
            onChange={(use_gpu) => save({ whisper: { use_gpu } })}
          />
        ) : (
          <p className="text-sm text-muted">
            {t(system ? 'settings.speech.cpu' : 'settings.speech.checking')}
          </p>
        )}
      </Group>
      <Group title={t('settings.model.face')} intro={t('settings.model.face.intro')}>
        <FaceModels />
      </Group>
    </>
  )
}
