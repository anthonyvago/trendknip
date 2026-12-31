import { openExternal } from '../api/bridge'
import { LINKS } from '../features/settings/links'
import { useI18n } from '../i18n'

/** What YouTube says about videos of others. Shown where the user chooses one, and nowhere else. */
export function OriginalNote() {
  const { t } = useI18n()
  return (
    <p className="max-w-prose text-xs text-muted">
      {t('discover.original')}{' '}
      <button
        type="button"
        className="cursor-pointer rounded-tk underline hover:text-text"
        onClick={() => void openExternal(LINKS.youtubeOriginal)}
      >
        {t('discover.original.link')}
      </button>
    </p>
  )
}
