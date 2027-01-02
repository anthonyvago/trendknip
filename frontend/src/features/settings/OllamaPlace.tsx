import { useState } from 'react'

import type { AiProvider } from '../../api/ai'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LinkButton, TextSetting } from './fields'
import { LINKS } from './links'
import { useSave } from './save'
import {
  checkAddress,
  completeOllamaAddress,
  isOwnNetwork,
  isThisComputer,
  LOCAL_OLLAMA,
  withoutHttps,
} from './validate'

/** On which computer Ollama runs, and right below that whether it answers there. */
export function OllamaPlace({
  provider,
  loading,
  onRetry,
}: {
  provider: AiProvider | undefined
  loading: boolean
  onRetry: () => void
}) {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const address = settings.providers.ollama?.base_url || LOCAL_OLLAMA
  const isHere = isThisComputer(address)
  // Chosen, but without an address yet.
  const [looking, setLooking] = useState(false)
  // Kept, so trying the other choice does not cost the address.
  const [other, setOther] = useState(isHere ? '' : address)
  const elsewhere = looking || !isHere
  const connect = (base_url: string) => save({ providers: { ollama: { base_url } } })

  const choices = [
    {
      label: t('settings.ollama.here'),
      checked: !elsewhere,
      choose: () => {
        setLooking(false)
        if (!isHere) connect(LOCAL_OLLAMA)
      },
    },
    {
      label: t('settings.ollama.elsewhere'),
      checked: elsewhere,
      choose: () => {
        setLooking(true)
        if (other) connect(other)
      },
    },
  ]

  return (
    <>
      <fieldset className="grid gap-2 text-sm">
        <legend className="mb-2 font-medium">{t('settings.ollama.where')}</legend>
        {choices.map(({ label, checked, choose }) => (
          <label key={label} className="flex cursor-pointer items-center gap-3">
            <input
              type="radio"
              name="ollama-place"
              checked={checked}
              onChange={choose}
              className="accent-accent"
            />
            {label}
          </label>
        ))}
      </fieldset>
      {elsewhere && (
        <TextSetting
          label={t('settings.address')}
          help={t('settings.ollama.address.help')}
          value={isHere ? '' : address}
          check={(text) => checkAddress(completeOllamaAddress(text))}
          onSave={(text) => {
            const complete = completeOllamaAddress(text)
            setOther(complete)
            connect(complete)
          }}
          inputMode="url"
          spellCheck={false}
          placeholder="192.168.1.20"
        />
      )}
      {!(elsewhere && isHere) && (
        <OllamaStatus
          address={address}
          provider={provider}
          loading={loading}
          onRetry={onRetry}
          onUse={connect}
        />
      )}
    </>
  )
}

function OllamaStatus({
  address,
  provider,
  loading,
  onRetry,
  onUse,
}: {
  address: string
  provider: AiProvider | undefined
  loading: boolean
  onRetry: () => void
  onUse: (address: string) => void
}) {
  const { t } = useI18n()
  if (!provider) {
    return (
      <p role="status" className="text-sm text-muted">
        {loading && t('settings.ai.checking')}
      </p>
    )
  }

  const isHere = isThisComputer(address)
  const host = new URL(address).hostname
  const place = isHere ? t('settings.ollama.place.here') : host
  const code = provider.detail_code
  const retry = (
    <Button busy={loading} onClick={onRetry}>
      {loading ? t('settings.ai.checking') : t('settings.ai.retry')}
    </Button>
  )

  if (code === 'ok' || code === 'no_models') {
    return (
      <div role="status" className="grid gap-1 text-sm">
        <p className="text-good">{t('settings.ollama.connected', { place })}</p>
        <p className="text-muted">
          {isHere
            ? t('settings.ollama.text.here')
            : t(isOwnNetwork(address) ? 'settings.ollama.text.network' : 'settings.ollama.text.away', {
                place,
              })}
        </p>
        {code === 'no_models' && <p>{t('settings.ollama.no_models')}</p>}
      </div>
    )
  }
  if (code === 'http_only') {
    const plain = withoutHttps(address)
    return (
      <div role="status" className="grid gap-3 text-sm">
        <p className="text-bad">{t('settings.ollama.http_only', { place })}</p>
        <div>
          <Button variant="primary" onClick={() => onUse(plain)}>
            {t('settings.ollama.use', { address: plain })}
          </Button>
        </div>
      </div>
    )
  }
  if (code === 'not_ollama') {
    return (
      <div role="status" className="grid gap-3 text-sm">
        <p className="text-bad">{t('settings.ollama.not_ollama')}</p>
        <div>{retry}</div>
      </div>
    )
  }
  if (code !== 'unreachable') {
    return (
      <div role="status" className="grid gap-3 text-sm">
        <p className="text-bad">{t('settings.ai.status.error')}</p>
        <div>{retry}</div>
      </div>
    )
  }
  return (
    <div role="status" className="grid gap-3 text-sm">
      <p className="text-bad">
        {t(isHere ? 'settings.ollama.silent.here' : 'settings.ollama.silent', { place })}
      </p>
      {!isHere && (
        <ul className="grid list-disc gap-1 pl-5">
          <li>{t('settings.ollama.check.on')}</li>
          <li>{t('settings.ollama.check.runs')}</li>
          <li>{t('settings.ollama.check.host')}</li>
          <li>{t('settings.ollama.check.firewall')}</li>
        </ul>
      )}
      <div className="flex flex-wrap gap-2">
        {retry}
        {isHere ? (
          <LinkButton href={LINKS.ollamaDownload}>{t('settings.ollama.get')}</LinkButton>
        ) : (
          <LinkButton href={LINKS.ollamaNetwork}>{t('settings.ollama.manual')}</LinkButton>
        )}
      </div>
    </div>
  )
}
