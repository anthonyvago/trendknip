import {
  useEffect,
  useRef,
  useState,
  type ClipboardEvent,
  type FormEvent,
  type KeyboardEvent,
} from 'react'

import {
  useCreateChoices,
  usePlan,
  useStartCreation,
  type Creation,
  type CreationOptions,
  type NewCreation,
  type Plan,
} from '../../api/create'
import { useSettings } from '../../api/settings'
import { useVoices } from '../../api/voices'
import { formatBytes } from '../../app/format'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AiNotice, noticeFor } from '../settings/AiNotice'
import { DEFAULT_COUNT } from '../voices/settings'
import { InspirationField } from './InspirationField'
import { Missing } from './Missing'
import { NoPictures } from './NoPictures'
import { createSettings, DRAWN, defaultOptions, effectiveOptions, picturesFor, voicesOf } from './options'
import { changedPlan, planDifference, type PlanChanges } from './plan'
import { PlanLine } from './PlanLine'

const EXAMPLES = ['single', 'series', 'given', 'tips'] as const
const EARLIER = 5
const MAX_STORIES = 10
/** Long enough not to ask at every letter. */
const PAUSE_MS = 250
const NO_FILES: File[] = []

interface Draft {
  prompt: string
  plan: PlanChanges
  options: Partial<CreationOptions>
  /** Null: the app writes the stories. */
  stories: string[] | null
}
const EMPTY: Draft = { prompt: '', plan: {}, options: {}, stories: null }

// Survives a visit to another screen.
let kept = EMPTY

export function PromptForm({
  creations,
  onStarted,
}: {
  creations: Creation[]
  onStarted: (creation: Creation) => void
}) {
  const { t, language: interfaceLanguage } = useI18n()
  const [draft, setDraft] = useState(kept)
  const change = (part: (current: Draft) => Partial<Draft>) =>
    setDraft((current) => {
      kept = { ...current, ...part(current) }
      return kept
    })
  const changeOptions = (part: Partial<CreationOptions>) =>
    change((current) => ({ options: { ...current.options, ...part } }))
  const field = useRef<HTMLTextAreaElement>(null)
  const [pasted, setPasted] = useState(NO_FILES)
  const settings = useSettings().data
  const choices = useCreateChoices()
  const start = useStartCreation()

  const { prompt, stories } = draft
  const text = prompt.trim()
  const [asked, setAsked] = useState(text)
  useEffect(() => {
    const timer = setTimeout(() => setAsked(text), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [text])
  const understood = usePlan(asked).data
  const ownPlan: Plan | null = stories && {
    subject: '',
    count: stories.length,
    seconds: 35,
    language: interfaceLanguage,
    different: true,
    tone: '',
    story: null,
    style: '',
    said: [],
  }
  const read = text && understood ? understood : ownPlan
  const plan = read && changedPlan(read, draft.plan)
  const language = plan?.language ?? interfaceLanguage
  const listed = useVoices(language, createSettings(settings).voice_count ?? DEFAULT_COUNT, {
    tone: understood?.voice_tone,
  }).data
  // The few that are always known come first in time, and the whole list replaces them.
  const voices = listed?.voices ?? voicesOf(choices.data, language)
  const options = effectiveOptions(
    defaultOptions(createSettings(settings), voices, language),
    draft.options,
    voices,
  )

  const sources = choices.data?.pictures
  const pictures =
    plan && sources ? picturesFor(plan.style, options.pictures, sources) : options.pictures
  // Nothing is drawn in silence when the prompt asks for something real.
  const noPictures = pictures.length === 0

  const written = stories?.map((story) => story.trim()).filter(Boolean) ?? []
  const writer = choices.data?.writer
  // A story in the prompt itself needs no AI either.
  // The app has stories of its own for a general prompt.
  const needsWriter =
    !stories && plan?.story == null && (plan?.count ?? 1) > (understood?.stories ?? 0)
  const longest = !needsWriter && plan?.story == null ? (understood?.longest_s ?? null) : null
  // The first thing that an ad or invitation cannot do without.
  const needed = stories ? undefined : understood?.missing?.[0]
  const ready =
    !noPictures &&
    (stories
      ? written.length > 0
      : text !== '' && !needed && (!needsWriter || writer?.ready !== false))
  const count = stories ? written.length : (plan?.count ?? 1)
  const model = options.voice.kind === 'computer' ? choices.data?.voice_model : null

  const send = async () => {
    if (!ready || start.isPending) return
    // The plan on the screen can be of a moment ago, so only what the user changed goes along.
    const creation: NewCreation = {
      prompt: text,
      ...(read && plan && { plan: planDifference(read, plan) }),
      // Always, so the video gets exactly what the screen shows.
      ...(choices.data && { options: { ...options, pictures } }),
      ...(stories && { stories: written }),
      ...(model && { confirm_download: true }),
    }
    const created = await start.mutateAsync(creation).catch(() => null)
    // The look and the characters stay, for the next video of a series.
    if (created) {
      onStarted(created)
      const { look, characters, inspirations } = options
      const style = look || characters.length ? { look, characters, inspirations } : {}
      change(() => ({ ...EMPTY, options: style }))
    }
  }
  const submit = (event: FormEvent) => {
    event.preventDefault()
    void send()
  }
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      void send()
    }
  }
  /** A screenshot, or files that were copied. Text goes where the cursor is. */
  const onPaste = (event: ClipboardEvent) => {
    const files = [...event.clipboardData.files]
    if (!files.length) return
    event.preventDefault()
    setPasted(files)
  }
  const use = (example: string) => {
    change(() => ({ prompt: example, plan: {}, stories: null }))
    field.current?.focus()
  }
  const setStories = (next: string[] | null) => change(() => ({ stories: next }))

  const earlier = [...new Set(creations.map((creation) => creation.prompt).filter(Boolean))].slice(
    0,
    EARLIER,
  )
  const provider = noticeFor(start.error)
  const chip =
    'max-w-full cursor-pointer truncate rounded-full border border-line px-3 py-1.5 text-left text-[0.8125rem] hover:border-muted'

  return (
    <>
    <form
      onSubmit={submit}
      onKeyDown={onKeyDown}
      onPaste={onPaste}
      className="grid grid-cols-1 gap-4"
    >
      <label htmlFor="prompt" className="sr-only">
        {t('create.prompt')}
      </label>
      <textarea
        ref={field}
        id="prompt"
        autoFocus
        rows={3}
        maxLength={4000}
        value={prompt}
        placeholder={t('create.prompt.placeholder')}
        onChange={(event) => {
          const { value } = event.target
          change(() => ({ prompt: value }))
        }}
        className="input min-h-24 resize-y text-base leading-relaxed"
      />
      {!text && !stories && !earlier.length && (
        <div role="group" aria-label={t('create.examples')} className="grid grid-cols-1 gap-2">
          <p className="text-xs text-muted">{t('create.examples')}</p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((example) => (
              <button
                key={example}
                type="button"
                className={chip}
                onClick={() => use(t(`create.example.${example}`))}
              >
                {t(`create.example.${example}`)}
              </button>
            ))}
          </div>
        </div>
      )}

      {stories && (
        <fieldset className="grid grid-cols-1 gap-3">
          <legend className="mb-2 text-sm font-medium">{t('create.stories')}</legend>
          <p className="text-xs text-muted">{t('create.stories.help')}</p>
          {stories.map((story, index) => (
            <textarea
              key={index}
              aria-label={t('create.stories.number', { number: index + 1 })}
              placeholder={t('create.stories.number', { number: index + 1 })}
              autoFocus={index === stories.length - 1}
              rows={4}
              maxLength={4000}
              value={story}
              onChange={(event) =>
                setStories(
                  stories.map((other, place) => (place === index ? event.target.value : other)),
                )
              }
              className="input resize-y"
            />
          ))}
          <div className="flex flex-wrap gap-2">
            {stories.length < MAX_STORIES && (
              <Button onClick={() => setStories([...stories, ''])}>
                {t('create.stories.add')}
              </Button>
            )}
            <Button variant="quiet" onClick={() => setStories(null)}>
              {t('create.stories.stop')}
            </Button>
          </div>
        </fieldset>
      )}

      {read && plan && (
        <PlanLine
          plan={plan}
          options={options}
          pictures={pictures}
          voices={voices}
          ownStories={stories !== null}
          about={{ prompt: asked }}
          onPlan={(part, value) =>
            change((current) => ({
              plan: { ...current.plan, [part]: { value, instead: read[part] } },
            }))
          }
          onOptions={changeOptions}
        />
      )}
      {!stories && plan && longest !== null && plan.seconds > longest && (
        <p className="text-sm text-muted">{t('create.story.longest', { seconds: longest })}</p>
      )}
      {needed && (
        <p role="status" className="rounded-tk border border-line bg-surface px-4 py-3 text-sm">
          {t(`create.ad.${needed}`)}
        </p>
      )}
      {!needed && needsWriter && writer && <Missing writer={writer} onOwnStories={() => setStories([''])} />}
      <ErrorNote error={choices.error}>
        <Button onClick={() => void choices.refetch()}>{t('create.writer.again')}</Button>
      </ErrorNote>
      <InspirationField value={options} onChange={changeOptions} pasted={pasted} />
      {!provider && <ErrorNote error={start.error} />}

      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Button type="submit" variant="primary" disabled={!ready} busy={start.isPending}>
          {t('create.make', { count: Math.max(1, count) })}
        </Button>
        {/* Without an AI that is needed, the note above has this button. */}
        {!stories && (writer?.ready || !needsWriter) && (
          <Button variant="quiet" onClick={() => setStories([''])}>
            {t('create.own_stories')}
          </Button>
        )}
        {model && (
          <p className="text-xs text-muted">
            {t('create.voice.download', { size: formatBytes(model.size_bytes, interfaceLanguage) })}
          </p>
        )}
      </div>

      {!stories && !text && earlier.length > 0 && (
        <div role="group" aria-label={t('create.earlier')} className="grid grid-cols-1 gap-2">
          <p className="text-xs text-muted">{t('create.earlier')}</p>
          <div className="flex flex-wrap gap-2">
            {earlier.map((other) => (
              <button key={other} type="button" className={chip} onClick={() => use(other)}>
                {other}
              </button>
            ))}
          </div>
        </div>
      )}

      {provider && (
        <AiNotice
          provider={provider}
          about="prompt"
          onCancel={start.reset}
          onAccepted={() => {
            start.reset()
            void send()
          }}
        />
      )}
    </form>
    {/* Outside the form, because a key has one of its own. */}
    {read && noPictures && !needed && (
      <NoPictures
        value={options.pictures.filter((id) => id !== DRAWN)}
        onChange={(value) => changeOptions({ pictures: value })}
        onDrawn={() =>
          change((current) => ({
            plan: { ...current.plan, style: { value: 'drawn', instead: read.style } },
          }))
        }
      />
    )}
    </>
  )
}
