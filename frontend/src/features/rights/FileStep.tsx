import { useId } from 'react'
import { Link } from 'react-router-dom'

import type { Source } from '../../api/projects'
import { useSettings } from '../../api/settings'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { IMPORT_SETTINGS } from './newVideo'
import { StartError } from './StartError'
import type { AnalysisFlow } from './useStartAnalysis'

/** Asks for the file of a video the app does not have, and says which file that is. */
export function FileStep({
  source,
  choose,
  onBack,
}: {
  source: Source
  choose: AnalysisFlow['choose']
  onBack: () => void
}) {
  const { t } = useI18n()
  const text = useId()
  const imports = useSettings().data?.imports
  const returnState = useReturnState()
  const fetchingIsOff =
    source.url !== null && imports && !(imports.youtube_enabled && imports.youtube_consent_at)
  const chosen = source.rights?.basis ?? 'own'
  // A video that the app made is not asked for a file.
  const basis = chosen === 'made' ? 'own' : chosen

  return (
    <div className="grid grid-cols-1 gap-4 text-sm">
      <div id={text} className="grid gap-2">
        <h3 className="font-semibold">{t('rights.file')}</h3>
        <p>{t(`rights.file.${basis}`)}</p>
        <p className="text-muted">{t('rights.file.saved')}</p>
      </div>
      <StartError error={choose.error} onSolved={choose.reset} />
      <div className="flex flex-wrap gap-2">
        <Button
          variant="primary"
          autoFocus
          aria-describedby={text}
          busy={choose.isPending}
          onClick={() => choose.mutate(source)}
        >
          {t('rights.file.choose')}
        </Button>
        <Button disabled={choose.isPending} onClick={onBack}>
          {t('rights.choose_again')}
        </Button>
      </div>
      {fetchingIsOff && (
        <p className="text-xs text-muted">
          {t('rights.file.fetching_off')}{' '}
          <Link to={IMPORT_SETTINGS} state={returnState} className="underline hover:text-text">
            {t('rights.import_settings')}
          </Link>
        </p>
      )}
    </div>
  )
}
