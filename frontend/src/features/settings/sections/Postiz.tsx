import { useI18n } from '../../../i18n'
import { Group, Note, TextSetting } from '../fields'
import { ConnectionTest } from '../ConnectionTest'
import { testPostiz } from '../requests'
import { useSave } from '../save'
import { SecretField } from '../SecretField'
import { checkAddress } from '../validate'

/** Postiz on a server of the user. */
export function Postiz() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { postiz_url: address } = settings.publish

  return (
    <>
      <Group title={t('settings.postiz.where')} intro={t('settings.postiz.intro')}>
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
        <Note>
          <h3 className="font-semibold">{t('settings.postiz.tiktok')}</h3>
          <p className="text-muted">{t('settings.postiz.tiktok.text')}</p>
          <p className="text-muted">{t('settings.postiz.youtube.text')}</p>
        </Note>
      </Group>
      <Group title={t('settings.postiz.connect')}>
        <SecretField
          name="postiz_api_key"
          label={t('settings.postiz.key')}
          help={t('settings.postiz.key.help')}
        />
        {settings.keys_present.postiz_api_key && address !== '' && (
          <ConnectionTest
            key={address}
            label={t('settings.postiz.test')}
            run={testPostiz}
            messages="settings.postiz.test"
          />
        )}
      </Group>
    </>
  )
}
