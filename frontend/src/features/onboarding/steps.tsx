import { formatDateTime } from '../../app/format'
import { useI18n, type MessageKey } from '../../i18n'
import { OwnChannelForm } from '../discover/OwnChannel'
import { useOwnChannels } from '../discover/sources'
import { ChannelTopic } from '../settings/ChannelTopic'
import { Choices, Note } from '../settings/fields'
import { PrivacySummary } from '../settings/PrivacySummary'
import { useSave } from '../settings/save'
import { YoutubeKey, YoutubeKeyGuide } from '../settings/YoutubeKey'
import type { SetupState } from './useSetupState'

export function Language() {
  const { t, language } = useI18n()
  const { settings, save } = useSave()
  return (
    <Choices
      label={t('onboarding.language.title')}
      value={settings.general.language ?? language}
      options={[
        { value: 'nl', label: 'Nederlands' },
        { value: 'en', label: 'English' },
      ]}
      onChange={(value) => save({ general: { language: value } })}
    />
  )
}

export function Terms({
  acceptedAt,
  agreed,
  onAgree,
}: {
  acceptedAt: string | null
  agreed: boolean
  onAgree: (agreed: boolean) => void
}) {
  const { t, language } = useI18n()
  return (
    <>
      <PrivacySummary />
      <Note>
        {acceptedAt ? (
          <p className="text-good">
            {t('onboarding.terms.accepted', { date: formatDateTime(acceptedAt, language) })}
          </p>
        ) : (
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={agreed}
              onChange={(event) => onAgree(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 accent-accent"
            />
            {t('onboarding.terms.agree')}
          </label>
        )}
      </Note>
    </>
  )
}

export function Youtube() {
  return (
    <>
      <YoutubeKeyGuide />
      <Note>
        <YoutubeKey />
      </Note>
    </>
  )
}

export function Channel() {
  const { t } = useI18n()
  const { settings } = useSave()
  const channels = useOwnChannels()
  return (
    <>
      <ChannelTopic />
      <section className="grid gap-3 border-t border-line pt-6">
        <h2 className="font-display text-base font-semibold">{t('onboarding.channel.videos')}</h2>
        {channels.length > 0 && (
          <p className="text-sm text-good">
            {t('onboarding.channel.added', {
              name: channels.map(({ label }) => label).join(', '),
            })}
          </p>
        )}
        {settings.keys_present.youtube_api_key ? (
          !channels.length && <OwnChannelForm />
        ) : (
          <p className="text-sm text-muted">{t('onboarding.channel.no_key')}</p>
        )}
      </section>
    </>
  )
}

export function Done({ setup }: { setup: SetupState }) {
  const { t } = useI18n()
  const { settings } = useSave()
  const items: { label: MessageKey; ready: boolean; wrong?: boolean; text: MessageKey }[] = [
    {
      label: 'onboarding.youtube.step',
      ready: setup.youtube === 'ok',
      wrong: setup.youtube === 'refused',
      text: `onboarding.done.youtube_${setup.youtube ?? 'none'}`,
    },
    {
      label: 'onboarding.channel.step',
      ready: setup.channel,
      text: setup.channel ? 'onboarding.done.channel_ok' : 'onboarding.done.youtube_none',
    },
    {
      label: 'onboarding.ai.step',
      ready: setup.ai,
      text: setup.ai ? `settings.ai.${settings.active_provider}` : 'onboarding.done.no_ai',
    },
    {
      label: 'onboarding.speech.step',
      ready: setup.speech !== null,
      text: `onboarding.done.speech_${setup.speech ?? 'missing'}`,
    },
  ]
  return (
    <dl className="divide-y divide-line border-y border-line">
      {items.map(({ label, ready, wrong, text }) => (
        <div key={label} className="grid grid-cols-[11rem_1fr] gap-4 py-3 text-sm">
          <dt className="font-medium">{t(label)}</dt>
          <dd className={ready ? 'text-good' : wrong ? 'text-bad' : 'text-muted'}>{t(text)}</dd>
        </div>
      ))}
    </dl>
  )
}
