import { useQueryClient } from '@tanstack/react-query'

import { useSettings } from '../../api/settings'
import { VOICES } from '../../api/voices'
import { useI18n } from '../../i18n'
import { LinkButton } from '../settings/fields'
import { LINKS } from '../settings/links'
import { SecretField } from '../settings/SecretField'

const SERVICES = [
  { id: 'elevenlabs', secret: 'elevenlabs_api_key', name: 'ElevenLabs', link: LINKS.elevenlabsKeys },
  { id: 'gemini', secret: 'gemini', name: 'Google', link: LINKS.geminiKeys },
] as const

/** How to get voices that sound human: a key per service, in plain steps, with what it costs. */
export function VoiceKeys() {
  const { t } = useI18n()
  const queries = useQueryClient()
  const present = useSettings().data?.keys_present
  const refresh = () => {
    void queries.invalidateQueries({ queryKey: VOICES })
    void queries.invalidateQueries({ queryKey: ['create', 'choices'] })
  }
  return (
    <ul className="grid gap-2">
      {SERVICES.map(({ id, secret, name, link }) => (
        <li key={id}>
          <details className="rounded-tk border border-line bg-surface px-3 py-2">
            <summary className="cursor-pointer rounded-tk text-sm font-medium">
              {name}
              <span className="font-normal text-muted">
                {' · '}
                {t(present?.[secret] ? 'voices.connected' : `voices.${id}.short`)}
              </span>
            </summary>
            <div className="grid grid-cols-1 justify-items-start gap-3 pt-3 text-sm">
              <ol className="grid list-decimal gap-1 pl-5">
                <li>{t(`voices.${id}.step1`)}</li>
                <li>{t(`voices.${id}.step2`)}</li>
                <li>{t('voices.step3')}</li>
              </ol>
              <LinkButton href={link}>{t('voices.open', { name })}</LinkButton>
              <div className="w-full">
                <SecretField name={secret} label={t('voices.key', { name })} onChange={refresh} />
              </div>
              <p className="text-xs text-muted">{t(`voices.${id}.cost`)}</p>
            </div>
          </details>
        </li>
      ))}
    </ul>
  )
}
