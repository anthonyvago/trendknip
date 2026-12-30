import { useI18n } from '../../../i18n'
import { Choices, Group, LinkButton, Note, TextSetting } from '../fields'
import { ConnectionTest } from '../ConnectionTest'
import { LINKS } from '../links'
import { testPostiz } from '../requests'
import { useSave } from '../save'
import { SecretField } from '../SecretField'
import { checkAddress } from '../validate'

export function Postiz() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { postiz_mode: mode, postiz_url: address } = settings.publish
  const complete = settings.keys_present.postiz_api_key && (mode === 'cloud' || address !== '')

  return (
    <>
      <Group title={t('settings.postiz.where')} intro={t('settings.postiz.intro')}>
        <Choices
          label={t('settings.postiz.where')}
          value={mode}
          onChange={(postiz_mode) => save({ publish: { postiz_mode } })}
          options={[
            {
              value: 'cloud',
              label: t('settings.postiz.cloud'),
              help: t('settings.postiz.cloud.help'),
            },
            {
              value: 'self_hosted',
              label: t('settings.postiz.own'),
              help: t('settings.postiz.own.help'),
              details: (
                <TextSetting
                  label={t('settings.address')}
                  help={t('settings.postiz.address.help')}
                  value={address}
                  check={checkAddress}
                  onSave={(postiz_url) => save({ publish: { postiz_url } })}
                  inputMode="url"
                  spellCheck={false}
                  placeholder="https://postiz.example.com/api"
                />
              ),
            },
          ]}
        />
        {mode === 'self_hosted' && (
          <Note>
            <h3 className="font-semibold">{t('settings.postiz.tiktok')}</h3>
            <p className="text-muted">{t('settings.postiz.tiktok.text')}</p>
            <p className="text-muted">{t('settings.postiz.youtube.text')}</p>
          </Note>
        )}
      </Group>
      <Group title={t('settings.postiz.connect')}>
        <SecretField
          name="postiz_api_key"
          label={t('settings.postiz.key')}
          help={t('settings.postiz.key.help')}
        />
        {mode === 'cloud' && !settings.keys_present.postiz_api_key && (
          <div>
            <LinkButton href={LINKS.postiz}>{t('settings.postiz.open')}</LinkButton>
          </div>
        )}
        {complete && (
          <ConnectionTest
            key={`${mode} ${address}`}
            label={t('settings.postiz.test')}
            run={testPostiz}
            messages="settings.postiz.test"
          />
        )}
      </Group>
    </>
  )
}
