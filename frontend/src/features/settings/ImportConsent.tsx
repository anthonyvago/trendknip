import { useI18n } from '../../i18n'
import { LinkButton } from './fields'
import { LINKS } from './links'

/** What the user has to know before the app may fetch videos (SPECIFICATION.md, 7.2). */
export function ImportConsent() {
  const { t } = useI18n()
  return (
    <>
      <p>{t('settings.imports.consent.terms')}</p>
      <ul className="grid list-disc gap-2 pl-5">
        <li>{t('settings.imports.consent.risk')}</li>
        <li>{t('settings.imports.consent.rights')}</li>
        <li>{t('settings.imports.consent.refusal')}</li>
      </ul>
      <p>{t('settings.imports.consent.alternative')}</p>
      <div>
        <LinkButton href={LINKS.youtubeTerms}>{t('settings.privacy.youtube_terms')}</LinkButton>
      </div>
    </>
  )
}

/** The settings that say: on, and explained. */
export const importsOn = () => ({
  imports: { youtube_enabled: true, youtube_consent_at: new Date().toISOString() },
})
