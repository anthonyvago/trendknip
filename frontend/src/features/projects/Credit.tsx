import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { useRefreshProjects, type Rights, type Source } from '../../api/projects'
import { saveRights } from '../../api/rights'
import { Button, ErrorNote, Field, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'

/** Who made the video, for material of others (SPECIFICATION.md, 3.3). */
export function Credit({ source, className = '' }: { source: Source; className?: string }) {
  const { t } = useI18n()
  const { rights } = source
  const [editing, setEditing] = useState(false)
  const change = useRef<HTMLButtonElement>(null)
  const wasEditing = useRef(false)

  // The button returns when the form closes, so the keyboard focus goes back to it.
  useEffect(() => {
    if (wasEditing.current && !editing) change.current?.focus()
    wasEditing.current = editing
  }, [editing])

  if (!rights || rights.basis === 'own' || rights.basis === 'made') return null
  return (
    <section aria-label={t('projects.credit')} className={`text-xs text-muted ${className}`}>
      <h2 className="font-medium text-text">{t('projects.credit')}</h2>
      {editing ? (
        <CreditForm sourceId={source.id} rights={rights} onClose={() => setEditing(false)} />
      ) : (
        <>
          <p className="mt-1 break-words select-text">
            {rights.attribution || t('projects.credit.none')}
          </p>
          {/* For Creative Commons the licence decides what the credit says. */}
          {rights.basis === 'permission' && (
            <button
              ref={change}
              type="button"
              className="mt-1 underline"
              onClick={() => setEditing(true)}
            >
              {t(rights.attribution ? 'projects.credit.change' : 'projects.credit.add')}
            </button>
          )}
        </>
      )}
      {rights.basis === 'permission' && rights.note && (
        <p className="mt-1 break-words">{t('projects.credit.permission', { note: rights.note })}</p>
      )}
    </section>
  )
}

function CreditForm({
  sourceId,
  rights,
  onClose,
}: {
  sourceId: string
  rights: Rights
  onClose: () => void
}) {
  const { t } = useI18n()
  const refresh = useRefreshProjects()
  const [text, setText] = useState(rights.attribution)
  const save = useMutation({
    mutationFn: async () => {
      if (rights.basis === 'made') return
      await saveRights(sourceId, { basis: rights.basis, attribution: text.trim() })
      await refresh()
    },
    onSuccess: onClose,
  })
  return (
    <form
      className="mt-1 grid gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate()
      }}
    >
      <Field label={t('projects.credit.label')} help={t('projects.credit.help')}>
        {(props) => (
          <TextInput
            {...props}
            autoFocus
            maxLength={1000}
            value={text}
            placeholder={t('projects.credit.example')}
            onChange={(event) => setText(event.target.value)}
          />
        )}
      </Field>
      <ErrorNote error={save.error} />
      <div className="flex gap-2">
        <Button type="submit" variant="primary" busy={save.isPending}>
          {t('projects.credit.save')}
        </Button>
        <Button variant="quiet" onClick={onClose}>
          {t('projects.credit.cancel')}
        </Button>
      </div>
    </form>
  )
}
