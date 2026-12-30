import { useState } from 'react'

import { useAiProviders, useRefreshAiProviders, type AiProvider } from '../../api/ai'
import type { ProviderName } from '../../api/settings'
import { Button, ErrorNote, Field, Select } from '../../components/ui'
import { hasMessage, useI18n, type MessageKey } from '../../i18n'
import { AiNotice, needsNotice, type AiService } from './AiNotice'
import { Choices, LinkButton, More, TextSetting, type Choice } from './fields'
import { LINKS } from './links'
import { NextAi } from './NextAnalysis'
import { OllamaDownload } from './OllamaDownload'
import { useSave } from './save'
import { SecretField } from './SecretField'
import { checkAddress } from './validate'

type CloudProvider = Extract<ProviderName, 'anthropic' | 'openai' | 'gemini'>

const METHODS: ProviderName[] = ['quick', 'ollama', 'anthropic', 'openai', 'gemini']
const KEY_PAGES: Record<CloudProvider, string> = {
  anthropic: LINKS.anthropicKeys,
  openai: LINKS.openaiKeys,
  gemini: LINKS.geminiKeys,
}
const isCloud = (name: ProviderName): name is CloudProvider => name in KEY_PAGES

/** How highlights are chosen: without AI, on this computer, or with a service. */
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
    details: name === 'quick' ? undefined : <ProviderSetup name={name} />,
  }))

  return (
    <>
      <NextAi />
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

function ProviderSetup({ name }: { name: Exclude<ProviderName, 'quick'> }) {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const providers = useAiProviders()
  const refresh = useRefreshAiProviders()
  const provider = providers.data?.find((item) => item.name === name)
  const saved = settings.providers[name] ?? { model: '', base_url: null }

  return (
    <>
      {isCloud(name) && (
        <div className="grid gap-3">
          <SecretField
            name={name}
            label={t('settings.ai.key')}
            onChange={() => void refresh()}
          />
          {!settings.keys_present[name] &&
            (provider?.requires_key === false ? (
              <p className="text-sm text-muted">{t('settings.ai.key.not_needed')}</p>
            ) : (
              // Another service has its own page for keys, which we do not know.
              !saved.base_url && (
                <div>
                  <LinkButton href={KEY_PAGES[name]}>{t('settings.ai.key.open')}</LinkButton>
                </div>
              )
            ))}
        </div>
      )}

      <ErrorNote error={providers.error} />
      <ProviderStatus
        name={name}
        provider={provider}
        loading={providers.isFetching}
        onRetry={() => void refresh()}
      />

      {provider?.available && (
        <ModelSelect
          provider={provider}
          value={saved.model}
          onChange={(model) => save({ providers: { [name]: { model } } })}
        />
      )}
      {name === 'ollama' && ['ok', 'no_models'].includes(provider?.detail_code ?? '') && (
        <OllamaDownload
          onDone={(model) => {
            if (!saved.model) save({ providers: { ollama: { model } } })
          }}
        />
      )}

      {(name === 'openai' || name === 'ollama') && (
        <More label={t(`settings.ai.address.${name}`)}>
          <TextSetting
            label={t('settings.address')}
            help={t(`settings.ai.address.${name}.help`)}
            value={saved.base_url ?? ''}
            // Empty means OpenAI itself. Ollama always needs an address.
            check={(text) => (name === 'openai' && !text ? null : checkAddress(text))}
            onSave={(address) => save({ providers: { [name]: { base_url: address || null } } })}
            inputMode="url"
            spellCheck={false}
          />
        </More>
      )}
    </>
  )
}

function ProviderStatus({
  name,
  provider,
  loading,
  onRetry,
}: {
  name: ProviderName
  provider: AiProvider | undefined
  loading: boolean
  onRetry: () => void
}) {
  const { t } = useI18n()
  if (!provider) {
    return loading ? <p className="text-sm text-muted">{t('settings.ai.checking')}</p> : null
  }
  // The key field above already asks for a missing key.
  if (provider.detail_code === 'no_key') return null

  const specific = `settings.ai.status.${name}.${provider.detail_code}`
  const general = `settings.ai.status.${provider.detail_code}`
  const message: MessageKey = hasMessage(specific)
    ? specific
    : hasMessage(general)
      ? general
      : 'settings.ai.status.error'
  if (provider.available) return <p className="text-sm text-good">{t(message)}</p>
  return (
    <div className="grid gap-3 text-sm">
      <p className="text-bad">{t(message)}</p>
      <div className="flex flex-wrap gap-2">
        {name === 'ollama' && provider.detail_code === 'unreachable' && (
          <LinkButton href={LINKS.ollamaDownload}>{t('settings.ollama.get')}</LinkButton>
        )}
        <Button disabled={loading} onClick={onRetry}>
          {loading ? t('settings.ai.checking') : t('settings.ai.retry')}
        </Button>
      </div>
    </div>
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
