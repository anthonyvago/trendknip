import { useQuery } from '@tanstack/react-query'

import { getHealth } from '../../../api/system'
import { Field, Select, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { AppUpdate } from '../../updates/AppUpdate'
import { Group } from '../fields'
import { useSave } from '../save'

export function Updates() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { updates } = settings
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth })

  return (
    <>
      <Group title={t('settings.updates.app')}>
        {/* Another channel can have another version, so an old answer has to go. */}
        <AppUpdate
          key={updates.channel}
          version={health.data?.version ?? '…'}
          channel={updates.channel}
        />
      </Group>
      <Group title={t('settings.updates.automatic')}>
        <Toggle
          label={t('settings.updates.check')}
          checked={updates.auto_check}
          onChange={(auto_check) => save({ updates: { auto_check } })}
        />
        <Toggle
          label={t('settings.updates.download')}
          help={t('settings.updates.download.help')}
          checked={updates.auto_check && updates.auto_download}
          disabled={!updates.auto_check}
          onChange={(auto_download) => save({ updates: { auto_download } })}
        />
        <Field label={t('settings.updates.channel')} help={t('settings.updates.channel.help')}>
          {(props) => (
            <Select
              {...props}
              className="max-w-72"
              value={updates.channel}
              onChange={(event) =>
                save({ updates: { channel: event.target.value as 'stable' | 'beta' } })
              }
            >
              <option value="stable">{t('settings.updates.stable')}</option>
              <option value="beta">{t('settings.updates.beta')}</option>
            </Select>
          )}
        </Field>
      </Group>
    </>
  )
}
