import { useState } from 'react'

import { useOllamaPull } from '../../api/ai'
import { Button, Field, ProgressBar, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { LinkButton } from './fields'
import { LINKS } from './links'

/** Download a model with Ollama, which runs on this computer. */
export function OllamaDownload({ onDone }: { onDone: (model: string) => void }) {
  const { t } = useI18n()
  const { pull, progress, stop } = useOllamaPull()
  const [name, setName] = useState('')
  const model = name.trim()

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
        error={pull.error ? t('settings.ollama.failed', { model: pull.variables ?? '' }) : undefined}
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
