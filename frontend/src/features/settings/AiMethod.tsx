import { useState } from 'react'

import { useAiProvider, useRefreshAiProviders, type AiProvider } from '../../api/ai'
import type { ProviderName } from '../../api/settings'
import { ErrorNote, Field, Select } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AiNotice, needsNotice, type AiService } from './AiNotice'
import { Choices, type Choice } from './fields'
import { NextAi } from './NextAnalysis'
import { OllamaDownload } from './OllamaDownload'
import { OldKeys } from './OldKeys'
import { OllamaPlace } from './OllamaPlace'
import { useSave } from './save'

const METHODS: ProviderName[] = ['quick', 'ollama']

/** How highlights are chosen: without AI, or with an AI on a computer of the user. */
export function AiMethod() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const [asking, setAsking] = useState<AiService | null>(null)

  const choose = (name: ProviderName) => {
    if (needsNotice(settings, name)) setAsking(name)
    else save({ active_provider: name })
  }

  const options = METHODS.map<Choice<ProviderName>>((name) => ({
    value: name,
    label: t(`settings.ai.${name}`),
    help: t(`settings.ai.${name}.help`),
    details: name === 'quick' ? undefined : <OllamaSetup />,
  }))

  return (
    <>
      <NextAi />
      <OldKeys />
      <Choices
        label={t('settings.ai.method')}
        value={settings.active_provider}
        options={options}
        onChange={choose}
      />
      {asking && (
        <AiNotice
          provider={asking}
          onAccepted={() => {
            save({ active_provider: asking })
            setAsking(null)
          }}
          onCancel={() => setAsking(null)}
        />
      )}
    </>
  )
}

function OllamaSetup() {
  const { settings, save } = useSave()
  const status = useAiProvider('ollama')
  const refresh = useRefreshAiProviders()
  const provider = status.data
  const model = settings.providers.ollama?.model ?? ''
  const use = (chosen: string) => save({ providers: { ollama: { model: chosen } } })

  return (
    <>
      <ErrorNote error={status.error} />
      <OllamaPlace
        provider={provider}
        loading={status.isFetching}
        onRetry={() => void refresh()}
      />
      {provider?.available && <ModelSelect provider={provider} value={model} onChange={use} />}
      {['ok', 'no_models'].includes(provider?.detail_code ?? '') && (
        <OllamaDownload
          onDone={(downloaded) => {
            if (!model) use(downloaded)
          }}
        />
      )}
    </>
  )
}

function ModelSelect({
  provider,
  value,
  onChange,
}: {
  provider: AiProvider
  value: string
  onChange: (model: string) => void
}) {
  const { t } = useI18n()
  const known = provider.models.some((model) => model.id === value)
  return (
    <Field
      label={t('settings.ai.model')}
      help={t('settings.ai.model.help')}
      error={known ? undefined : t(`settings.next.problem.${value ? 'model_gone' : 'no_model'}`)}
    >
      {(props) => (
        <Select {...props} value={value} onChange={(event) => onChange(event.target.value)}>
          {!value && <option value="">{t('settings.ai.model.choose')}</option>}
          {value && !known && <option value={value}>{value}</option>}
          {provider.models.map((model) => (
            <option key={model.id} value={model.id}>
              {model.name}
            </option>
          ))}
        </Select>
      )}
    </Field>
  )
}
