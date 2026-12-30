import type { Source } from '../../api/projects'
import { useI18n } from '../../i18n'

/** Who made the video, for material of others (SPECIFICATION.md, 3.3). */
export function Credit({ source, className = '' }: { source: Source; className?: string }) {
  const { t } = useI18n()
  const { rights } = source
  if (!rights || rights.basis === 'own') return null
  return (
    <section aria-label={t('projects.credit')} className={`text-xs text-muted ${className}`}>
      <h2 className="font-medium text-text">{t('projects.credit')}</h2>
      <p className="mt-1 break-words select-text">{rights.attribution || t('projects.credit.none')}</p>
      {rights.basis === 'permission' && rights.note && (
        <p className="mt-1 break-words">{t('projects.credit.permission', { note: rights.note })}</p>
      )}
    </section>
  )
}
