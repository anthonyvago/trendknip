import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { useChangeStyle, useCreateStyle, useDeleteStyle, type VideoStyle } from '../../api/generate'
import { useSettings, type ProviderName } from '../../api/settings'
import { Button, Dialog, ErrorNote, Field, TextInput, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'
import { TextArea } from '../publish/parts'
import { useReturnState } from '../settings/returnTo'
import { nameOf } from './styles'

const AI_NAMES: Record<Exclude<ProviderName, 'quick'>, string> = {
  ollama: 'Ollama',
  anthropic: 'Anthropic',
  openai: 'OpenAI',
  gemini: 'Gemini',
}

/** An idea in a few words, which becomes a style with examples. */
export function NewStyle({
  onCreated,
  onClose,
}: {
  onCreated: (style: VideoStyle) => void
  onClose: () => void
}) {
  const { t } = useI18n()
  const settings = useSettings().data
  const returnState = useReturnState()
  const create = useCreateStyle()
  const [idea, setIdea] = useState('')
  const [wantsAi, setWantsAi] = useState(true)

  const method = settings?.active_provider ?? 'quick'
  const ai = method === 'quick' ? null : AI_NAMES[method]
  const mayAsk = method !== 'quick' && !settings?.ai_receivers[method].needs_notice

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!idea.trim() || create.isPending) return
    create.mutate({ idea: idea.trim(), use_ai: mayAsk && wantsAi }, { onSuccess: onCreated })
  }

  return (
    <Dialog title={t('create.new.title')} onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4">
        <Field label={t('create.new.idea')} help={t('create.new.idea.example')}>
          {(props) => (
            <TextArea
              {...props}
              data-autofocus
              rows={3}
              maxLength={500}
              value={idea}
              onChange={({ target }) => setIdea(target.value)}
            />
          )}
        </Field>
        {ai && mayAsk ? (
          <Toggle
            label={t('create.new.ai', { name: ai })}
            help={t('create.new.ai.help', { name: ai })}
            checked={wantsAi}
            onChange={setWantsAi}
          />
        ) : (
          <div className="grid gap-1 text-xs text-muted">
            <p>{t(ai ? 'create.new.ai.notice' : 'create.new.ai.none')}</p>
            <Link
              to="/settings/ai"
              state={returnState}
              className="justify-self-start underline hover:text-text"
            >
              {t('create.new.ai.settings')}
            </Link>
          </div>
        )}
        <ErrorNote error={create.error} />
        <div className="flex flex-wrap justify-end gap-2">
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button type="submit" variant="primary" disabled={!idea.trim()} busy={create.isPending}>
            {t('create.new.confirm')}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

export function EditStyle({ style, onClose }: { style: VideoStyle; onClose: () => void }) {
  const { t } = useI18n()
  const change = useChangeStyle()
  const [name, setName] = useState(style.name ?? '')
  const [look, setLook] = useState(style.look)
  const complete = Boolean(name.trim() && look.trim())

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!complete || change.isPending) return
    change.mutate({ id: style.id, name: name.trim(), look: look.trim() }, { onSuccess: onClose })
  }

  return (
    <Dialog title={t('create.edit.title')} onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4">
        <Field label={t('create.edit.name')}>
          {(props) => (
            <TextInput
              {...props}
              maxLength={40}
              value={name}
              onChange={({ target }) => setName(target.value)}
            />
          )}
        </Field>
        <Field label={t('create.edit.look')} help={t('create.edit.look.help')}>
          {(props) => (
            <TextArea
              {...props}
              rows={6}
              maxLength={600}
              value={look}
              onChange={({ target }) => setLook(target.value)}
            />
          )}
        </Field>
        <ErrorNote error={change.error} />
        <div className="flex flex-wrap justify-end gap-2">
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button type="submit" variant="primary" disabled={!complete} busy={change.isPending}>
            {t('create.edit.save')}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

export function DeleteStyle({ style, onClose }: { style: VideoStyle; onClose: () => void }) {
  const { t } = useI18n()
  const remove = useDeleteStyle()
  return (
    <Dialog
      title={t('create.delete.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button
            variant="danger"
            busy={remove.isPending}
            onClick={() => remove.mutate(style.id, { onSuccess: onClose })}
          >
            {t('create.style.delete')}
          </Button>
        </>
      }
    >
      <p className="font-medium break-words">{nameOf(style, t)}</p>
      <p>{t('create.delete.text')}</p>
      <ErrorNote error={remove.error} />
    </Dialog>
  )
}
