import { useQueryClient } from '@tanstack/react-query'

import { useSettings } from '../../api/settings'
import { useI18n } from '../../i18n'
import { LinkButton } from '../settings/fields'
import { LINKS } from '../settings/links'
import { SecretField } from '../settings/SecretField'
import type { PictureSettingsProps } from './pictureSettings'

/** The free key of a website with stock videos, and what goes there. */
function StockKey({ site, onReady }: PictureSettingsProps & { site: 'pexels' | 'pixabay' }) {
  const { t } = useI18n()
  const queries = useQueryClient()
  const secret = `${site}_api_key` as const
  const present = useSettings().data?.keys_present[secret] ?? false
  const name = { pexels: 'Pexels', pixabay: 'Pixabay' }[site]
  return (
    <div className="grid gap-3 border-t border-line pt-3">
      <p className="text-xs text-muted">{t('stock.help', { name })}</p>
      <p className="text-xs text-muted">{t('stock.people')}</p>
      <div>
        <LinkButton href={site === 'pexels' ? LINKS.pexelsKey : LINKS.pixabayKey}>
          {t('stock.open', { name })}
        </LinkButton>
      </div>
      <SecretField
        name={secret}
        label={t('stock.key', { name })}
        onChange={() => {
          void queries.invalidateQueries({ queryKey: ['create', 'choices'] })
          if (!present) onReady()
        }}
      />
    </div>
  )
}

export const PexelsKey = (props: PictureSettingsProps) => <StockKey site="pexels" {...props} />
export const PixabayKey = (props: PictureSettingsProps) => (
  <StockKey site="pixabay" {...props} />
)
