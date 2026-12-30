import { useI18n, type MessageKey } from '../../i18n'
import { LinkButton } from './fields'
import { LINKS } from './links'

const TOPICS = ['local', 'youtube', 'ai', 'people', 'rights'] as const

/** What the app does with data and what the user is responsible for, in plain words. */
export function PrivacySummary() {
  const { t } = useI18n()
  return (
    <div className="grid gap-5">
      <dl className="grid gap-4 text-sm">
        {TOPICS.map((topic) => {
          const key = `settings.privacy.${topic}` satisfies MessageKey
          return (
            <div key={topic} className="grid gap-1">
              <dt className="font-semibold">{t(key)}</dt>
              <dd className="text-muted">{t(`${key}.text`)}</dd>
            </div>
          )
        })}
      </dl>
      <div className="flex flex-wrap gap-2">
        <LinkButton href={LINKS.youtubeTerms}>{t('settings.privacy.youtube_terms')}</LinkButton>
        <LinkButton href={LINKS.googlePrivacy}>{t('settings.privacy.google_privacy')}</LinkButton>
      </div>
    </div>
  )
}
