import { useContext } from 'react'
import { Link } from 'react-router-dom'

import { useAiProvider } from '../../api/ai'
import { useSettings } from '../../api/settings'
import { Button, shortAddress } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { findProblem } from '../settings/useAiState'
import { StartFailed } from './startFailed'

/**
 * What keeps the chosen AI from working, before the work starts instead of halfway.
 * Nothing waits for this check: while it runs, there is simply no message.
 */
export function AiProblem({ onWithoutAi }: { onWithoutAi: () => void }) {
  const { t } = useI18n()
  const returnState = useReturnState()
  const settings = useSettings().data
  const method = settings?.active_provider ?? 'quick'
  const provider = useAiProvider(method).data
  const alreadySaid = useContext(StartFailed)
  if (!settings || method === 'quick' || !provider) return null

  const { model = '', base_url = null } = settings.providers[method] ?? {}
  const problem = findProblem(settings, method, model, provider)
  // The start asks to read the notice, in a dialog of its own.
  if (!problem || problem === 'notice' || alreadySaid) return null

  const silent = method === 'ollama' && problem === 'unreachable'
  return (
    <div role="alert" className="grid gap-3 rounded-tk border border-bad px-4 py-3 text-sm">
      <p>
        {silent
          ? t('error.ai_ollama_unreachable', { address: shortAddress(base_url) })
          : t(`settings.next.problem.${problem}`)}
      </p>
      <div className="flex flex-wrap gap-2">
        <Link to="/settings/ai" state={returnState} className="btn btn-secondary">
          {t('rights.ai.fix')}
        </Link>
        <Button onClick={onWithoutAi}>{t('rights.ai.without')}</Button>
      </div>
    </div>
  )
}
