import { useState } from 'react'

import { useOllamaPull } from '../../api/ai'
import { ApiError } from '../../api/client'
import { Button, Field, ProgressBar, TextInput, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LinkButton } from './fields'
import { LINKS } from './links'

/** Download a model with Ollama, which runs on this computer. */
export function OllamaDownload({ onDone }: { onDone: (model: string) => void }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { pull, progress, stop } = useOllamaPull()
  const [name, setName] = useState('')
  const model = name.trim()

  // Codes with an explanation of their own; anything else is usually a wrong name.
  const code = pull.error instanceof ApiError ? pull.error.code : ''
  const problem = !pull.error
    ? undefined
    : ['cloud_model', 'ai_ollama_unreachable', 'backend_unreachable'].includes(code)
      ? errorText(pull.error)
      : t('settings.ollama.failed', { model: pull.variables })

  if (pull.isPending) {
    return (
      <div className="grid gap-3 text-sm">
        <p>{t('settings.ollama.downloading', { model: pull.variables })}</p>
        <ProgressBar
          value={progress}
          label={t('settings.ollama.downloading', { model: pull.variables })}
        />
        <p className="text-xs text-muted">{t('settings.ollama.stay')}</p>
        <div>
          <Button onClick={stop}>{t('settings.ollama.stop')}</Button>
        </div>
      </div>
    )
  }

  return (
    <form
      className="grid gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        if (!model) return
        pull.mutate(model, {
          onSuccess: (finished) => {
            if (!finished) return
            setName('')
            onDone(model)
          },
        })
      }}
    >
      <Field
        label={t('settings.ollama.pull')}
        help={t('settings.ollama.pull.help')}
        error={problem}
      >
        {(props) => (
          <div className="flex gap-2">
            <TextInput
              {...props}
              value={name}
              autoComplete="off"
              spellCheck={false}
              onChange={(event) => setName(event.target.value)}
            />
            <Button type="submit" disabled={!model}>
              {t('settings.ollama.pull.start')}
            </Button>
          </div>
        )}
      </Field>
      <div>
        <LinkButton href={LINKS.ollamaModels}>{t('settings.ollama.browse')}</LinkButton>
      </div>
    </form>
  )
}
