import { useState } from 'react'

import { useChangeMadeVoices, useMadeVoices } from '../../api/voices'
import { Button, ErrorNote, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'

/** The voices that the user described and kept: another name, or away with it. */
export function MadeVoices() {
  const { t } = useI18n()
  const { data = [], error } = useMadeVoices()
  const { rename, remove } = useChangeMadeVoices()
  const [leaving, setLeaving] = useState<string | null>(null)
  if (!data.length) return <ErrorNote error={error} />
  return (
    <details>
      <summary className="w-fit cursor-pointer rounded-tk text-sm font-medium text-muted hover:text-text">
        {t('voices.made', { count: data.length })}
      </summary>
      <ul className="grid grid-cols-1 gap-3 pt-3">
        {data.map(({ id, voice }) => (
          <li key={id} className="grid grid-cols-1 gap-1.5 rounded-tk border border-line p-3">
            <div className="flex flex-wrap items-center gap-2">
              <TextInput
                aria-label={t('voices.made.name', { name: voice.name })}
                className="max-w-56 min-w-32 flex-1"
                maxLength={60}
                defaultValue={voice.name}
                onBlur={({ target }) => {
                  const name = target.value.trim()
                  if (name && name !== voice.name) rename.mutate({ id, name })
                }}
              />
              <span className="text-xs text-muted">{t(`voices.source.${voice.source}`)}</span>
              {leaving !== id && (
                <Button aria-label={t('voices.made.delete_name', { name: voice.name })} onClick={() => setLeaving(id)}>
                  {t('voices.made.delete')}
                </Button>
              )}
            </div>
            <p className="text-xs text-muted">{voice.description}</p>
            {leaving === id && (
              <div role="alert" className="grid justify-items-start gap-2 text-sm">
                <p>{t('voices.made.delete_sure')}</p>
                <div className="flex gap-2">
                  <Button onClick={() => setLeaving(null)}>{t('create.cancel')}</Button>
                  <Button
                    variant="primary"
                    busy={remove.isPending}
                    onClick={() => remove.mutate(id, { onSuccess: () => setLeaving(null) })}
                  >
                    {t('voices.made.delete')}
                  </Button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
      <ErrorNote error={remove.error ?? rename.error} />
    </details>
  )
}
