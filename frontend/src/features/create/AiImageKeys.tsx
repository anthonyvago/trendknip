import { useQueryClient } from '@tanstack/react-query'

import { useSettings, type Settings } from '../../api/settings'
import { Field, Select } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LinkButton } from '../settings/fields'
import { LINKS } from '../settings/links'
import { useSave } from '../settings/save'
import { SecretField } from '../settings/SecretField'
import type { PictureSettingsProps } from './pictureSettings'

const SERVICES = [
  { id: 'openai', name: 'OpenAI', link: LINKS.openaiKeys },
  { id: 'gemini', name: 'Google', link: LINKS.geminiKeys },
] as const

type Service = Settings['create']['image_service']

/** Keys of the services that make pictures. The same keys as for choosing highlights. */
export function AiImageKeys({ onReady }: PictureSettingsProps) {
  const { t } = useI18n()
  const queries = useQueryClient()
  const { save } = useSave()
  const settings = useSettings().data
  const present = SERVICES.filter(({ id }) => settings?.keys_present[id])
  return (
    <div className="grid gap-3 border-t border-line pt-3">
      <p className="text-xs text-muted">{t('ai_image.help')}</p>
      {SERVICES.map(({ id, name, link }) => (
        <div key={id} className="grid gap-2">
          <SecretField
            name={id}
            label={t('stock.key', { name })}
            onChange={() => {
              void queries.invalidateQueries({ queryKey: ['create', 'choices'] })
              if (present.length === 0) onReady()
            }}
          />
          {!settings?.keys_present[id] && (
            <div>
              <LinkButton href={link}>{t('stock.open', { name })}</LinkButton>
            </div>
          )}
        </div>
      ))}
      {present.length > 1 && (
        <Field label={t('ai_image.service')}>
          {(props) => (
            <Select
              {...props}
              value={settings?.create.image_service ?? ''}
              onChange={(event) =>
                save({ create: { image_service: (event.target.value || null) as Service } })
              }
            >
              <option value="">{t('ai_image.service.auto')}</option>
              {SERVICES.map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      )}
    </div>
  )
}
