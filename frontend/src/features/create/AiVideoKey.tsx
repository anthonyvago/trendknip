import { useQueryClient } from '@tanstack/react-query'

import { useSettings } from '../../api/settings'
import { useI18n } from '../../i18n'
import { LinkButton } from '../settings/fields'
import { LINKS } from '../settings/links'
import { SecretField } from '../settings/SecretField'
import type { PictureSettingsProps } from './pictureSettings'

/** The key of Google, which is the same as for choosing highlights and AI pictures. */
export function AiVideoKey({ onReady }: PictureSettingsProps) {
  const { t } = useI18n()
  const queries = useQueryClient()
  const present = useSettings().data?.keys_present.gemini ?? false
  return (
    <div className="grid gap-3 border-t border-line pt-3">
      <p className="text-xs text-muted">{t('ai_video.help')}</p>
      {!present && (
        <div>
          <LinkButton href={LINKS.geminiKeys}>{t('stock.open', { name: 'Google' })}</LinkButton>
        </div>
      )}
      <SecretField
        name="gemini"
        label={t('stock.key', { name: 'Google' })}
        onChange={() => {
          void queries.invalidateQueries({ queryKey: ['create', 'choices'] })
          if (!present) onReady()
        }}
      />
    </div>
  )
}
