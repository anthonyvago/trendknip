import { useSetSecret, useSettings } from '../../api/settings'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Note } from './fields'

const NAMES: Record<string, string> = {
  anthropic: 'Anthropic',
  openai: 'OpenAI',
  gemini: 'Google Gemini',
  elevenlabs_api_key: 'ElevenLabs',
  postiz_api_key: 'Postiz Cloud',
}

/** Keys of services from earlier versions. They stay until the user removes them. */
export function OldKeys() {
  const { t } = useI18n()
  const keys = useSettings().data?.old_keys ?? []
  const secret = useSetSecret()
  if (!keys.length) return null
  return (
    <Note>
      <h3 className="font-semibold">{t('settings.old_keys')}</h3>
      <p className="text-muted">{t('settings.old_keys.help')}</p>
      <ul className="grid gap-2">
        {keys.map((name) => (
          <li key={name} className="flex flex-wrap items-center justify-between gap-2">
            <span>{NAMES[name] ?? name}</span>
            <Button
              aria-label={t('settings.old_keys.remove_name', { name: NAMES[name] ?? name })}
              busy={secret.isPending && secret.variables?.name === name}
              onClick={() => secret.mutate({ name, value: null })}
            >
              {t('settings.old_keys.remove')}
            </Button>
          </li>
        ))}
      </ul>
      <ErrorNote error={secret.error} />
    </Note>
  )
}
