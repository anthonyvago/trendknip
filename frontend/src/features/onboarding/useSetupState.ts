import { useYoutubeKeyTest } from '../../api/discover'
import { isDownloading, useModels } from '../../api/models'
import { useI18n, type Language } from '../../i18n'
import { useOwnChannels } from '../discover/sources'
import { useSave } from '../settings/save'
import { useAiState } from '../settings/useAiState'

export interface SetupState {
  language: Language
  youtube: 'ok' | 'refused' | 'untested' | 'testing' | null
  /** False when the chosen AI still misses a key, a model, or a connection. */
  ai: boolean
  /** The user told something about their channel. */
  channel: boolean
  speech: 'installed' | 'downloading' | null
}

// Codes that say something about the key itself. A reached limit means that it works.
const WORKS = ['ok', 'quota_exceeded']
const REFUSED = ['key_invalid', 'api_not_enabled']

function keyState({ data, isFetching }: ReturnType<typeof useYoutubeKeyTest>) {
  if (isFetching) return 'testing'
  if (data && WORKS.includes(data.code)) return 'ok'
  return data && REFUSED.includes(data.code) ? 'refused' : 'untested'
}

/** What is ready, for the summary and for the choice between "next" and "skip". */
export function useSetupState(): SetupState {
  const { language } = useI18n()
  const { settings } = useSave()
  const ai = useAiState()
  const test = useYoutubeKeyTest()
  const model = useModels().data?.find((item) => item.id === settings.whisper.model)

  return {
    language,
    youtube: settings.keys_present.youtube_api_key ? keyState(test) : null,
    ai: !ai.checking && ai.problem === null,
    channel: useOwnChannels().length > 0 || settings.clips.channel_topic !== '',
    speech: model?.installed ? 'installed' : model && isDownloading(model) ? 'downloading' : null,
  }
}
