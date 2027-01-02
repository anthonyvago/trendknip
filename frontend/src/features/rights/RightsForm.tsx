import { useMutation } from '@tanstack/react-query'
import { useEffect, useId, useRef, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'

import type { Source } from '../../api/projects'
import { saveRights, type Basis, type RightsChoice } from '../../api/rights'
import { Button, Field, TextInput } from '../../components/ui'
import { useFocusAfterRemoval } from '../../components/useFocusAfterRemoval'
import { useI18n } from '../../i18n'
import { showFeed } from '../discover/session'
import { ContributionField } from './ContributionField'
import { useRightsDraft, type Choice } from './drafts'
import { MAKE_CLIPS, type NewVideo } from './newVideo'
import { StartError } from './StartError'
import { isAboutAi, StartFailed } from './startFailed'

const CHOICES: Choice[] = ['own', 'permission', 'creative_commons', 'none']

type Props = {
  /** Continue with the source, for example by starting the analysis. The button stays busy until then. */
  onConfirmed: (source: Source) => Promise<void> | void
  /** Shown right above the button. */
  children?: ReactNode
  /** Goes with the choice "permission". The user can change it in the project. */
  suggestedCredit?: string
  /** The user came back to change the choice. */
  takeFocus?: boolean
  question?: string
  /** Text on the button. */
  startLabel?: string
  /** Stores the answer in another way than with this one source. */
  save?: (answer: RightsChoice) => Promise<Source>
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
export function RightsForm({ source, video, onConfirmed, children, suggestedCredit, takeFocus = false, question, startLabel, save }: Props) {
  const { t } = useI18n()
  const name = useId()
  const { choice, note, contribution, change } = useRightsDraft(video?.draftId ?? source!.id, {
    choice: source?.rights && source.rights.basis !== 'made' ? source.rights.basis : null,
    note: source?.rights?.note ?? '',
    contribution: source?.rights?.contribution ?? null,
  })
  const ofOthers = choice === 'permission' || choice === 'creative_commons'

  // Ready to confirm: the keyboard is at the answer, but the user gives it.
  const form = useRef<HTMLFormElement>(null)
  const asked = (useLocation().state as typeof MAKE_CLIPS | null)?.makeClips === true || takeFocus
  useEffect(() => {
    if (!asked) return
    form.current?.querySelector<HTMLInputElement>('input:checked, input')?.focus({ preventScroll: true })
    form.current?.scrollIntoView({ block: 'nearest' })
  }, [asked])
  const { target: button, onFocus } = useFocusAfterRemoval<HTMLButtonElement>()

  // Only the website can tell that a video has this licence, so not for a local file.
  const choices = CHOICES.filter(
    (option) => option !== 'creative_commons' || video !== undefined || source.url !== null,
  )
  const site = video?.site ?? 'YouTube'
  const mayUseCreativeCommons =
    Boolean(video?.credit) || source?.rights?.basis === 'creative_commons'
  const attribution =
    choice === 'creative_commons'
      ? (video?.credit ?? source?.rights?.attribution)
      : choice === 'permission' && suggestedCredit
  const ready =
    choice !== null && choice !== 'none' && (choice !== 'permission' || note.trim() !== '')

  const confirm = useMutation({
    mutationFn: async (basis: Basis) => {
      const answer = {
        basis,
        ...(basis === 'permission' && {
          note: note.trim(),
          ...(suggestedCredit && { attribution: suggestedCredit }),
        }),
        ...(basis !== 'own' && contribution && { contribution }),
      }
      await onConfirmed(
        save
          ? await save(answer)
          : video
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
    <form ref={form} onSubmit={submit} onFocus={onFocus} className="grid grid-cols-1 gap-4">
      <fieldset className="grid min-w-0 grid-cols-1 gap-2" disabled={confirm.isPending}>
        <legend className="mb-2 text-sm font-medium">{question ?? t('rights.question')}</legend>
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
                  : option === 'own' && video?.ownChannel
                    ? t('rights.own.channel', { channel: video.ownChannel })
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
      {attribution && (
        <div className="grid grid-cols-1 gap-1 text-xs text-muted">
          <p>{t('rights.attribution')}</p>
          <p className="rounded-tk bg-bg px-2.5 py-2 wrap-anywhere text-text">
            {attribution}
          </p>
          {choice === 'permission' && <p>{t('rights.attribution.change')}</p>}
          {choice === 'creative_commons' && (
            <>
              {video?.shareAlike && <p>{t('rights.share_alike')}</p>}
              <p>{t('rights.attribution.limits', { site })}</p>
            </>
          )}
        </div>
      )}
      {ofOthers && (
        <ContributionField
          value={contribution}
          disabled={confirm.isPending}
          onChange={(value) => change({ contribution: value })}
        />
      )}
      {choice === 'none' ? (
        <div className="grid justify-items-start gap-3 text-sm">
          <p role="status">{t('rights.blocked')}</p>
          <Link to="/discover" state={showFeed({ view: 'mine' })} className="btn btn-secondary">
            {t('rights.blocked.mine')}
          </Link>
          <Link
            to="/discover"
            state={showFeed({ view: 'default', license: 'creativeCommon' })}
            className="btn btn-secondary"
          >
            {t('rights.blocked.creative_commons')}
          </Link>
        </div>
      ) : (
        <StartFailed.Provider value={isAboutAi(confirm.error)}>{children}</StartFailed.Provider>
      )}

      <StartError error={confirm.error} onSolved={confirm.reset} />
      <Button ref={button} type="submit" variant="primary" disabled={!ready} busy={confirm.isPending}>
        {confirm.isPending ? t('rights.starting') : (startLabel ?? t('rights.start'))}
      </Button>
      {choice !== 'none' && <p className="text-xs text-muted">{t('rights.people')}</p>}
    </form>
  )
}
