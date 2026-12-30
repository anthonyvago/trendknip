import { Field, Select } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { ThemeSettings } from '../../customise/ThemeSettings'
import { Group } from '../fields'
import { useSave } from '../save'

export function Appearance() {
  const { t } = useI18n()
  const { settings, save } = useSave()

  return (
    <>
      <Group title={t('settings.language')}>
        <Field label={t('settings.language.label')}>
          {(props) => (
            <Select
              {...props}
              className="max-w-72"
              value={settings.general.language ?? ''}
              onChange={(event) =>
                save({ general: { language: (event.target.value || null) as 'nl' | 'en' | null } })
              }
            >
              <option value="">{t('settings.language.system')}</option>
              <option value="nl">Nederlands</option>
              <option value="en">English</option>
            </Select>
          )}
        </Field>
      </Group>
      <Group title={t('settings.theme')} intro={t('customise.theme.intro')}>
        <ThemeSettings />
      </Group>
    </>
  )
}
