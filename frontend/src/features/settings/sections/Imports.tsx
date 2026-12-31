import { useState } from 'react'

import { Button, Dialog, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Group, NumberSetting } from '../fields'
import { ImportConsent, importsOn } from '../ImportConsent'
import { useSave } from '../save'

const DEFAULT_DAYS = 14

export function Imports() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { imports } = settings
  const [asking, setAsking] = useState(false)
  const days = imports.delete_sources_after_days

  const turnOn = () => {
    save(importsOn())
    setAsking(false)
  }

  return (
    <>
      <Group title={t('settings.imports.youtube')} intro={t('settings.imports.youtube.intro')}>
        <Toggle
          label={t('settings.imports.youtube.toggle')}
          help={t('settings.imports.youtube.help')}
          checked={imports.youtube_enabled}
          onChange={(on) => (on ? setAsking(true) : save({ imports: { youtube_enabled: false } }))}
        />
      </Group>
      <Group title={t('settings.imports.cleanup')} intro={t('settings.imports.cleanup.intro')}>
        <Toggle
          label={t('settings.imports.cleanup.toggle')}
          checked={days !== null}
          onChange={(on) =>
            save({ imports: { delete_sources_after_days: on ? DEFAULT_DAYS : null } })
          }
        />
        {days !== null && (
          <NumberSetting
            label={t('settings.imports.cleanup.days')}
            help={t('settings.imports.cleanup.days.help')}
            value={days}
            min={1}
            max={365}
            onSave={(value) => save({ imports: { delete_sources_after_days: value } })}
          />
        )}
      </Group>
      {asking && (
        <Dialog
          title={t('settings.imports.consent.title')}
          onClose={() => setAsking(false)}
          footer={
            <>
              <Button onClick={() => setAsking(false)}>{t('settings.imports.consent.cancel')}</Button>
              <Button variant="primary" onClick={turnOn}>
                {t('settings.imports.consent.accept')}
              </Button>
            </>
          }
        >
          <ImportConsent />
        </Dialog>
      )}
    </>
  )
}
