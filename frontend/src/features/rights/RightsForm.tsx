import { useMutation } from '@tanstack/react-query'
import { useId, type FormEvent, type ReactNode } from 'react'

import type { Source } from '../../api/projects'
import { saveRights, type Basis } from '../../api/rights'
import { Button, Field, TextInput } from '../../components/ui'
import { useFocusAfterRemoval } from '../../components/useFocusAfterRemoval'
import { useI18n } from '../../i18n'
import { useRightsDraft, type Choice } from './drafts'
import type { NewVideo } from './newVideo'
import { StartError } from './StartError'

const CHOICES: Choice[] = ['own', 'permission', 'creative_commons', 'none']

type Props = {
  /** Continue with the source, for example by starting the analysis. The button stays busy until then. */
  onConfirmed: (source: Source) => Promise<void> | void
  /** Shown right above the button. */
  children?: ReactNode
} & (
  | { source: Source; video?: undefined }
  | { video: NewVideo; source?: Source }
)

function Option({
  choice,
  selected,
  disabled,
  help,
  name,
  onSelect,
}: {
  choice: Choice
  selected: boolean
  disabled: boolean
  help: string
  name: string
  onSelect: () => void
}) {
  const { t } = useI18n()
  const id = `${name}-${choice}`
  return (
    <div
      className={`relative grid grid-cols-[auto_minmax(0,1fr)] gap-x-2.5 rounded-tk border px-3 py-2 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent ${
        selected ? 'border-accent' : disabled ? 'border-line' : 'border-line hover:border-muted'
      }`}
    >
      <input
        id={id}
        type="radio"
        name={name}
        checked={selected}
        disabled={disabled}
        aria-describedby={`${id}-help`}
        onChange={onSelect}
        className="relative z-10 mt-1 self-start accent-accent outline-none"
      />
      <label
        htmlFor={id}
        className={`text-sm font-medium after:absolute after:inset-0 ${disabled ? 'text-muted' : 'cursor-pointer'}`}
      >
        {t(`rights.${choice}`)}
      </label>
      <p id={`${id}-help`} className="col-start-2 text-xs text-muted">
        {help}
      </p>
    </div>
  )
}

/**
 * Asks why the user may use a video, and stores the answer with the source.
 * Without an answer no analysis starts (SPECIFICATION.md, 3.3).
 */
export function RightsForm({ source, video, onConfirmed, children }: Props) {
  const { t } = useI18n()
  const name = useId()
  const { choice, note, change } = useRightsDraft(video?.draftId ?? source!.id, {
    choice: source?.rights?.basis ?? null,
    note: source?.rights?.note ?? '',
  })
  const { target: button, onFocus } = useFocusAfterRemoval<HTMLButtonElement>()

  // Only the website can tell that a video has this licence, so not for a local file.
  const choices = CHOICES.filter(
    (option) => option !== 'creative_commons' || video !== undefined || source.url !== null,
  )
  const site = video?.site ?? 'YouTube'
  const mayUseCreativeCommons =
    video?.creativeCommons || source?.rights?.basis === 'creative_commons'
  const attribution = video
    ? [`"${video.title}"`, video.maker, video.url, 'CC BY'].filter(Boolean).join(' | ')
    : source.rights?.attribution
  const ready =
    choice !== null && choice !== 'none' && (choice !== 'permission' || note.trim() !== '')

  const confirm = useMutation({
    mutationFn: async (basis: Basis) => {
      const answer = basis === 'permission' ? { basis, note: note.trim() } : { basis }
      await onConfirmed(
        video
          ? await video.createSource(answer)
          : await saveRights(source.id, answer),
      )
    },
  })
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (ready) confirm.mutate(choice)
  }

  return (
    <form onSubmit={submit} onFocus={onFocus} className="grid gap-4">
      <fieldset className="grid gap-2" disabled={confirm.isPending}>
        <legend className="mb-2 text-sm font-medium">{t('rights.question')}</legend>
        {choices.map((option) => {
          const unavailable = option === 'creative_commons' && !mayUseCreativeCommons
          return (
            <Option
              key={option}
              choice={option}
              name={name}
              selected={choice === option}
              disabled={unavailable}
              help={
                unavailable
                  ? t('rights.creative_commons.unavailable', { site })
                  : t(`rights.${option}.help`)
              }
              onSelect={() => change({ choice: option })}
            />
          )
        })}
      </fieldset>

      {choice === 'permission' && (
        <Field label={t('rights.note')} help={t('rights.note.help')}>
          {(props) => (
            <TextInput
              {...props}
              required
              value={note}
              placeholder={t('rights.note.example')}
              onChange={(event) => change({ note: event.target.value })}
            />
          )}
        </Field>
      )}
      {choice === 'creative_commons' && attribution && (
        <div className="grid gap-1 text-xs text-muted">
          <p>{t('rights.attribution')}</p>
          <p className="rounded-tk bg-bg px-2.5 py-2 break-words text-text">{attribution}</p>
          <p>{t('rights.attribution.limits', { site })}</p>
        </div>
      )}
      {choice === 'none' ? (
        <p role="status" className="text-sm">
          {t('rights.blocked')}
        </p>
      ) : (
        children
      )}

      <StartError error={confirm.error} onSolved={confirm.reset} />
      <Button ref={button} type="submit" variant="primary" disabled={!ready} busy={confirm.isPending}>
        {t(confirm.isPending ? 'rights.starting' : 'rights.start')}
      </Button>
      {choice !== 'none' && <p className="text-xs text-muted">{t('rights.people')}</p>}
    </form>
  )
}
