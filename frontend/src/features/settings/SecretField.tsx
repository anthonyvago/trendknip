import { useState } from 'react'

import { useSetSecret, useSettings, type SecretName } from '../../api/settings'
import { Button, Dialog, Field, TextInput, useErrorText } from '../../components/ui'
import { useFocusAfterRemoval } from '../../components/useFocusAfterRemoval'
import { useI18n } from '../../i18n'

/** Set, replace, or remove a key. The value is never shown: the backend does not return it. */
export function SecretField({
  name,
  label,
  help,
  onChange,
}: {
  name: SecretName
  label: string
  help?: string
  onChange?: () => void
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const present = useSettings().data?.keys_present[name] ?? false
  const secret = useSetSecret()
  const [editing, setEditing] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [draft, setDraft] = useState('')
  // Saving swaps the field for the buttons to replace or remove the key.
  const { target: replace, onFocus } = useFocusAfterRemoval<HTMLButtonElement>()

  const store = (value: string | null) =>
    secret.mutate(
      { name, value },
      {
        onSuccess: () => {
          setDraft('')
          setEditing(false)
          setRemoving(false)
          onChange?.()
        },
      },
    )
  const saveDraft = () => {
    if (draft.trim() && !secret.isPending) store(draft.trim())
  }
  const cancel = () => {
    setDraft('')
    setEditing(false)
    secret.reset()
  }

  if (present && !editing) {
    return (
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2" role="group" aria-label={label} onFocus={onFocus}>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{label}</p>
          <p className="text-xs text-good">{t('settings.secret.present')}</p>
        </div>
        <div className="flex gap-2">
          <Button ref={replace} onClick={() => setEditing(true)}>{t('settings.secret.replace')}</Button>
          <Button variant="quiet" onClick={() => setRemoving(true)}>
            {t('settings.secret.remove')}
          </Button>
        </div>
        {removing && (
          <Dialog
            title={t('settings.secret.remove_title')}
            onClose={() => setRemoving(false)}
            footer={
              <>
                <Button onClick={() => setRemoving(false)}>{t('settings.cancel')}</Button>
                <Button variant="danger" busy={secret.isPending} onClick={() => store(null)}>
                  {t('settings.secret.remove_confirm')}
                </Button>
              </>
            }
          >
            <p>{t('settings.secret.remove_text')}</p>
            {secret.error && <p className="text-bad">{errorText(secret.error)}</p>}
          </Dialog>
        )}
      </div>
    )
  }

  return (
    <form
      onFocus={onFocus}
      onSubmit={(event) => {
        event.preventDefault()
        saveDraft()
      }}
      onBlur={(event) => {
        // A pasted key is saved when the user moves on. Switching to another window
        // also takes the focus away, but then the field stays the active element.
        const leaves = !event.currentTarget.contains(event.relatedTarget)
        if (leaves && document.activeElement !== event.target) saveDraft()
      }}
    >
      <Field
        label={label}
        help={help ?? t('settings.secret.help')}
        error={secret.error ? errorText(secret.error) : undefined}
      >
        {(props) => (
          <div className="flex gap-2">
            <TextInput
              {...props}
              type="password"
              autoComplete="off"
              spellCheck={false}
              autoFocus={editing}
              value={draft}
              placeholder={t('settings.secret.placeholder')}
              onChange={(event) => setDraft(event.target.value)}
            />
            <Button type="submit" disabled={!draft.trim()} busy={secret.isPending}>
              {t('settings.secret.save')}
            </Button>
            {editing && (
              // Safari does not focus buttons, so without this the field would save first.
              <Button variant="quiet" onMouseDown={(e) => e.preventDefault()} onClick={cancel}>
                {t('settings.cancel')}
              </Button>
            )}
          </div>
        )}
      </Field>
    </form>
  )
}
