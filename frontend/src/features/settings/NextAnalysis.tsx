import { useState, type ReactNode } from 'react'

import { isDownloading, type Model } from '../../api/models'
import { formatBytes } from '../../app/format'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AiNotice, needsNotice } from './AiNotice'
import { useSave } from './save'
import { useAiState } from './useAiState'
import { useModelName } from './useModelName'

function Next({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="grid gap-1 border-l-2 border-accent pl-3 text-sm">
      {children}
    </div>
  )
}

/** Which method the next analysis uses to choose highlights, or why that will not work. */
export function NextAi() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { method, model, problem, checking } = useAiState()
  const [reading, setReading] = useState(false)

  if (method === 'quick') return <Next>{t('settings.next.quick')}</Next>
  if (checking && !problem) return <Next>{t('settings.ai.checking')}</Next>
  if (!problem) {
    return (
      <Next>
        {t('settings.next.ai', {
          service: method === 'ollama' ? 'Ollama' : t(`settings.ai.${method}`),
          model: model ?? '',
        })}
      </Next>
    )
  }
  return (
    <>
      <Next>
        <p className="font-medium text-bad">{t('settings.next.blocked')}</p>
        <p>{t(`settings.next.problem.${problem}`)}</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {problem === 'notice' && (
            <Button onClick={() => setReading(true)}>{t('settings.next.read')}</Button>
          )}
          <Button onClick={() => save({ active_provider: 'quick' })}>
            {t('settings.next.without_ai')}
          </Button>
        </div>
      </Next>
      {reading && needsNotice(settings, method) && (
        <AiNotice
          provider={method}
          onAccepted={() => setReading(false)}
          onCancel={() => setReading(false)}
        />
      )}
    </>
  )
}

/** Which speech model the next analysis uses. A missing one is downloaded by then. */
export function NextSpeech({ chosen }: { chosen: Model | undefined }) {
  const { t, language } = useI18n()
  const modelName = useModelName()
  if (!chosen) {
    return (
      <Next>
        <p className="font-medium text-bad">{t('settings.next.blocked')}</p>
        <p>{t('settings.next.speech_gone')}</p>
      </Next>
    )
  }
  const params = { name: modelName(chosen.id), size: formatBytes(chosen.size_bytes, language) }
  return (
    <Next>
      <p>{t('settings.next.speech', params)}</p>
      {!chosen.installed && !isDownloading(chosen) && (
        <p className="text-muted">{t('settings.next.speech_download', params)}</p>
      )}
    </Next>
  )
}
