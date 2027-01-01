import { useQueryClient } from '@tanstack/react-query'

import { useSettings } from '../../api/settings'
import { VOICES } from '../../api/voices'
import { useI18n } from '../../i18n'
import { LinkButton } from '../settings/fields'
import { LINKS } from '../settings/links'
import { SecretField } from '../settings/SecretField'

const GOOGLE = 'Google'

/** How to get voices that sound human: a free key, in plain steps. */
export function VoiceKeys() {
  const { t } = useI18n()
  const queries = useQueryClient()
  const present = useSettings().data?.keys_present
  const refresh = () => {
    void queries.invalidateQueries({ queryKey: VOICES })
    void queries.invalidateQueries({ queryKey: ['create', 'choices'] })
  }
  return (
    <details className="rounded-tk border border-line bg-surface px-3 py-2">
      <summary className="cursor-pointer rounded-tk text-sm font-medium">
        {GOOGLE}
        <span className="font-normal text-muted">
          {' · '}
          {t(present?.gemini ? 'voices.connected' : 'voices.gemini.short')}
        </span>
      </summary>
      <div className="grid grid-cols-1 justify-items-start gap-3 pt-3 text-sm">
        <ol className="grid list-decimal gap-1 pl-5">
          <li>{t('voices.gemini.step1')}</li>
          <li>{t('voices.gemini.step2')}</li>
          <li>{t('voices.step3')}</li>
        </ol>
        <LinkButton href={LINKS.geminiKeys}>{t('voices.open', { name: GOOGLE })}</LinkButton>
        <div className="w-full">
          <SecretField name="gemini" label={t('voices.key', { name: GOOGLE })} onChange={refresh} />
        </div>
        <p className="text-sm">{t('gemini.no_billing')}</p>
        <p className="text-xs text-muted">{t('gemini.limit')}</p>
      </div>
    </details>
  )
}
