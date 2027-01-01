import { Link } from 'react-router-dom'

import { useSettings } from '../../api/settings'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { isOwnNetwork, isThisComputer } from '../settings/validate'
import { AiProblem } from './AiProblem'

/**
 * What one click will do with the text of a video, before that click, and whether the AI
 * is there to do it.
 */
export function MethodNote({
  withoutAi,
  onWithoutAi,
}: {
  /** Only this time. The settings stay as they are. */
  withoutAi: boolean
  onWithoutAi: (without: boolean) => void
}) {
  const { t } = useI18n()
  const settings = useSettings().data
  const returnState = useReturnState()
  if (!settings) return null

  const method = withoutAi ? 'quick' : settings.active_provider
  const model = settings.providers[method]?.model
  const address = settings.providers[method]?.base_url ?? null
  const service =
    method === 'quick' || !address || isThisComputer(address) ? null : new URL(address).hostname

  return (
    <>
      {!withoutAi && <AiProblem onWithoutAi={() => onWithoutAi(true)} />}
      <div className="grid gap-1 text-xs text-muted">
        <p className="text-sm font-medium text-text">
          {t(method === 'quick' ? 'rights.method.quick' : `settings.ai.${method}`)}
          {method !== 'quick' && model && ` (${model})`}
        </p>
        {service === null ? (
          <p>{t('rights.method.local')}</p>
        ) : isOwnNetwork(address) ? (
          <p>{t('rights.method.network', { service })}</p>
        ) : (
          <p>{t('rights.method.sends', { service })}</p>
        )}
        {withoutAi && (
          <button
            type="button"
            onClick={() => onWithoutAi(false)}
            className="justify-self-start underline hover:text-text"
          >
            {t('rights.ai.with')}
          </button>
        )}
        <Link
          to="/settings/ai"
          state={returnState}
          className="justify-self-start underline hover:text-text"
        >
          {t('rights.method.change')}
        </Link>
      </div>
    </>
  )
}
