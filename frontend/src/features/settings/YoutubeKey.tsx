import type { ReactNode } from 'react'

import { useYoutubeKeyTest } from '../../api/discover'
import { useSettings } from '../../api/settings'
import { useI18n } from '../../i18n'
import { TestButton } from './ConnectionTest'
import { LinkButton } from './fields'
import { LINKS } from './links'
import { SecretField } from './SecretField'

function Step({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return (
    <li className="grid grid-cols-1 gap-2 border-l-2 border-line pb-1 pl-4 text-sm">
      <h3 className="font-semibold">{title}</h3>
      <p className="text-muted">{text}</p>
      {children && <div className="grid grid-cols-1 justify-items-start gap-3">{children}</div>}
    </li>
  )
}

const FORM = ['name', 'api', 'application', 'ignore', 'create'] as const

/** How to make a key in Google Cloud. Button names are in English, as Google shows them. */
export function YoutubeKeyGuide() {
  const { t } = useI18n()
  return (
    <ol className="grid grid-cols-1 gap-5">
      <Step title={t('settings.youtube.step1')} text={t('settings.youtube.step1.text')}>
        <LinkButton href={LINKS.googleNewProject}>{t('settings.youtube.step1.open')}</LinkButton>
      </Step>
      <Step title={t('settings.youtube.step2')} text={t('settings.youtube.step2.text')}>
        <LinkButton href={LINKS.googleYoutubeApi}>{t('settings.youtube.step2.open')}</LinkButton>
      </Step>
      <Step title={t('settings.youtube.step3')} text={t('settings.youtube.step3.text')}>
        <LinkButton href={LINKS.googleCredentials}>{t('settings.youtube.step3.open')}</LinkButton>
        <ul className="grid list-disc gap-1.5 pl-4 text-muted">
          {FORM.map((part) => (
            <li key={part}>{t(`settings.youtube.step3.${part}`)}</li>
          ))}
        </ul>
      </Step>
      <Step title={t('settings.youtube.step4')} text={t('settings.youtube.step4.text')} />
    </ol>
  )
}

export function YoutubeKey() {
  const { t } = useI18n()
  const present = useSettings().data?.keys_present.youtube_api_key ?? false
  const test = useYoutubeKeyTest()
  return (
    <div className="grid gap-3">
      <SecretField name="youtube_api_key" label={t('settings.youtube.key')} />
      {present && (
        <TestButton
          label={t('settings.youtube.test')}
          messages="settings.youtube.test"
          running={test.isFetching}
          result={test.data}
          error={test.error}
          onRun={() => void test.refetch()}
        />
      )}
    </div>
  )
}
