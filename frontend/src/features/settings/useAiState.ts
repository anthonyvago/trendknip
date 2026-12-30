import { useAiProviders } from '../../api/ai'
import type { ProviderName, Settings } from '../../api/settings'
import { needsNotice } from './AiNotice'
import { useSave } from './save'

/** What keeps the chosen AI from working. */
export type AiProblem =
  | 'notice'
  | 'no_key'
  | 'bad_key'
  | 'no_model'
  | 'model_gone'
  | 'no_models'
  | 'unreachable'
  | 'rate_limited'
  | 'error'

export interface AiState {
  method: ProviderName
  /** Name of the chosen model, if there is one. */
  model: string | null
  problem: AiProblem | null
  checking: boolean
}

/** Whether the next analysis can use the chosen method, for every screen that shows it. */
export function useAiState(): AiState {
  const { settings } = useSave()
  const method = settings.active_provider
  const { data, isPending } = useAiProviders(method !== 'quick')
  if (method === 'quick') return { method, model: null, problem: null, checking: false }

  const chosen = settings.providers[method]?.model ?? ''
  const provider = data?.find((item) => item.name === method)
  const model = provider?.models.find((item) => item.id === chosen)
  return {
    method,
    model: chosen ? (model?.name ?? chosen) : null,
    problem: findProblem(settings, method, chosen, provider),
    checking: isPending,
  }
}

type Provider = NonNullable<ReturnType<typeof useAiProviders>['data']>[number]

export function findProblem(
  settings: Settings,
  method: ProviderName,
  chosen: string,
  provider: Provider | undefined,
): AiProblem | null {
  if (needsNotice(settings, method)) return 'notice'
  if (!provider) return chosen ? null : 'no_model'
  if (provider.detail_code !== 'ok') return provider.detail_code
  if (!chosen) return 'no_model'
  return provider.models.some((item) => item.id === chosen) ? null : 'model_gone'
}
