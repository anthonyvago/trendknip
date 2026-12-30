import type { ReactNode } from 'react'

import { useSettings } from '../../api/settings'
import { useI18n } from '../../i18n'
import { ConnectionTest } from './ConnectionTest'
import { LinkButton } from './fields'
import { LINKS } from './links'
import { testYoutubeKey } from './requests'
import { SecretField } from './SecretField'

function Step({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return (
    <li className="grid gap-2 border-l-2 border-line pb-1 pl-4 text-sm">
      <h3 className="font-semibold">{title}</h3>
      <p className="text-muted">{text}</p>
      {children && <div>{children}</div>}
    </li>
  )
}

/** How to make a key in Google Cloud. Button names are in English, as Google shows them. */
export function YoutubeKeyGuide() {
  const { t } = useI18n()
  return (
    <ol className="grid gap-5">
      <Step title={t('settings.youtube.step1')} text={t('settings.youtube.step1.text')}>
        <LinkButton href={LINKS.googleNewProject}>{t('settings.youtube.step1.open')}</LinkButton>
      </Step>
      <Step title={t('settings.youtube.step2')} text={t('settings.youtube.step2.text')}>
        <LinkButton href={LINKS.googleYoutubeApi}>{t('settings.youtube.step2.open')}</LinkButton>
      </Step>
      <Step title={t('settings.youtube.step3')} text={t('settings.youtube.step3.text')}>
        <LinkButton href={LINKS.googleCredentials}>{t('settings.youtube.step3.open')}</LinkButton>
      </Step>
      <Step title={t('settings.youtube.step4')} text={t('settings.youtube.step4.text')} />
    </ol>
  )
}

export function YoutubeKey() {
  const { t } = useI18n()
  const present = useSettings().data?.keys_present.youtube_api_key ?? false
  return (
    <div className="grid gap-3">
      <SecretField name="youtube_api_key" label={t('settings.youtube.key')} />
      {present && (
        <ConnectionTest
          label={t('settings.youtube.test')}
          run={testYoutubeKey}
          messages="settings.youtube.test"
        />
      )}
    </div>
  )
}
