import { useSettings } from '../../api/settings'
import type { Channel, ChannelSettings as Values, Problem } from '../../api/publish'
import { Select, Toggle } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { defaultSettings, platformName, settingsOf, type Draft, type UpdateDraft } from './draft'
import { CheckedField, Step } from './parts'
import { useProblemText } from './problems'

interface Props {
  values: Values
  set: (name: string, value: string | boolean) => void
  errorFor: (name: string) => string | undefined
}

function Choice({
  name,
  label,
  help,
  options,
  values,
  set,
  errorFor,
}: Props & {
  name: string
  label: MessageKey
  help?: MessageKey
  options: Record<string, MessageKey>
}) {
  const { t } = useI18n()
  return (
    <CheckedField label={t(label)} help={help && t(help)} error={errorFor(name)}>
      {(control) => (
        <Select
          {...control}
          className="aria-invalid:border-bad"
          value={String(values[name])}
          onChange={(event) => set(name, event.target.value)}
        >
          {Object.entries(options).map(([value, text]) => (
            <option key={value} value={value}>
              {t(text)}
            </option>
          ))}
        </Select>
      )}
    </CheckedField>
  )
}

function Toggles({
  title,
  items,
  values,
  set,
}: Props & { title: MessageKey; items: Record<string, MessageKey> }) {
  const { t } = useI18n()
  return (
    <fieldset className="grid content-start gap-2.5">
      <legend className="mb-2 text-sm font-medium">{t(title)}</legend>
      {Object.entries(items).map(([name, label]) => (
        <Toggle
          key={name}
          label={t(label)}
          checked={values[name] === true}
          onChange={(value) => set(name, value)}
        />
      ))}
    </fieldset>
  )
}

function TikTokSettings(props: Props) {
  const { t } = useI18n()
  const selfHosted = useSettings().data?.publish.postiz_mode === 'self_hosted'
  const direct = props.values.content_posting_method === 'DIRECT_POST'
  return (
    <>
      <Choice
        {...props}
        name="content_posting_method"
        label="publish.tiktok.method"
        help={direct ? undefined : 'publish.tiktok.method.help'}
        options={{
          DIRECT_POST: 'publish.tiktok.method.DIRECT_POST',
          UPLOAD: 'publish.tiktok.method.UPLOAD',
        }}
      />
      {direct && (
        <>
          <Choice
            {...props}
            name="privacy_level"
            label="publish.tiktok.privacy"
            options={{
              SELF_ONLY: 'publish.tiktok.privacy.SELF_ONLY',
              MUTUAL_FOLLOW_FRIENDS: 'publish.tiktok.privacy.MUTUAL_FOLLOW_FRIENDS',
              FOLLOWER_OF_CREATOR: 'publish.tiktok.privacy.FOLLOWER_OF_CREATOR',
              PUBLIC_TO_EVERYONE: 'publish.tiktok.privacy.PUBLIC_TO_EVERYONE',
            }}
          />
          <Toggles
            {...props}
            title="publish.tiktok.allow"
            items={{
              comment: 'publish.tiktok.comment',
              duet: 'publish.tiktok.duet',
              stitch: 'publish.tiktok.stitch',
            }}
          />
          <Toggles
            {...props}
            title="publish.tiktok.disclose"
            items={{
              brand_organic_toggle: 'publish.tiktok.brand_organic',
              brand_content_toggle: 'publish.tiktok.brand_content',
            }}
          />
        </>
      )}
      <p className="text-xs text-muted min-[1100px]:col-span-2">
        {selfHosted && (
          <strong className="font-semibold text-text">
            {t('publish.tiktok.own_app.self_hosted')}{' '}
          </strong>
        )}
        {t('publish.tiktok.own_app')}
      </p>
    </>
  )
}

function PlatformSettings({ provider, ...props }: Props & { provider: string }) {
  switch (provider) {
    case 'youtube':
      return (
        <Choice
          {...props}
          name="type"
          label="publish.youtube.type"
          options={{
            private: 'publish.youtube.type.private',
            unlisted: 'publish.youtube.type.unlisted',
            public: 'publish.youtube.type.public',
          }}
        />
      )
    case 'instagram':
    case 'instagram-standalone':
      return (
        <Choice
          {...props}
          name="post_type"
          label="publish.instagram.type"
          options={{ post: 'publish.instagram.type.post', story: 'publish.instagram.type.story' }}
        />
      )
    default:
      return <TikTokSettings {...props} />
  }
}

/** Only channels that need a choice are listed. */
export function ChannelSettings({
  channels,
  draft,
  update,
  problems,
}: {
  channels: Channel[]
  draft: Draft
  update: UpdateDraft
  problems: Problem[]
}) {
  const { t } = useI18n()
  const problemText = useProblemText()
  const adjustable = channels.filter(
    ({ provider }) => Object.keys(defaultSettings(provider)).length > 0,
  )
  if (adjustable.length === 0) return null

  return (
    <Step title={t('publish.settings.title')} help={t('publish.settings.help')}>
      <div className="-my-4 divide-y divide-line">
        {adjustable.map((channel) => (
          <fieldset key={channel.id} className="py-4">
            <legend className="float-left mb-3 w-full text-sm font-semibold">
              {channel.name}
              <span className="font-normal text-muted"> · {platformName(channel.provider)}</span>
            </legend>
            <div className="clear-both grid gap-x-6 gap-y-4 min-[1100px]:grid-cols-2">
              <PlatformSettings
                provider={channel.provider}
                values={settingsOf(draft, channel)}
                set={(name, value) =>
                  update(({ settings }) => ({
                    settings: {
                      ...settings,
                      [channel.id]: { ...settings[channel.id], [name]: value },
                    },
                  }))
                }
                errorFor={(name) => {
                  const problem = problems.find(
                    (p) => p.field === `settings.${name}` && p.channelId === channel.id,
                  )
                  return problem && problemText(problem, channel.name)
                }}
              />
            </div>
          </fieldset>
        ))}
      </div>
    </Step>
  )
}
