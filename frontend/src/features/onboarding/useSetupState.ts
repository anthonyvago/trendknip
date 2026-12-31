import { isDownloading, useModels } from '../../api/models'
import { useI18n, type Language } from '../../i18n'
import { useSave } from '../settings/save'
import { useAiState } from '../settings/useAiState'

export interface SetupState {
  language: Language
  youtube: boolean
  /** False when the chosen AI still misses a key, a model, or a connection. */
  ai: boolean
  speech: 'installed' | 'downloading' | null
}

/** What is ready, for the summary and for the choice between "next" and "skip". */
export function useSetupState(): SetupState {
  const { language } = useI18n()
  const { settings } = useSave()
  const ai = useAiState()
  const model = useModels().data?.find((item) => item.id === settings.whisper.model)

  return {
    language,
    youtube: settings.keys_present.youtube_api_key,
    ai: !ai.checking && ai.problem === null,
    speech: model?.installed ? 'installed' : model && isDownloading(model) ? 'downloading' : null,
  }
}
