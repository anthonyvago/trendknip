import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'

import { Button } from '../components/ui'
import { AiMethod } from '../features/settings/AiMethod'
import { SaveProvider, useSave } from '../features/settings/save'
import { SpeechModels } from '../features/settings/SpeechModels'
import { Channel, Done, Language, Terms, Youtube } from '../features/onboarding/steps'
import { useSetupState } from '../features/onboarding/useSetupState'
import { ADD_VIDEO } from '../features/projects/useAddVideos'
import { useI18n } from '../i18n'

const STEPS = ['language', 'terms', 'youtube', 'channel', 'ai', 'speech', 'done'] as const
type Step = (typeof STEPS)[number]

/** First start. The router shows nothing else until this is done. */
export function Onboarding() {
  return (
    <SaveProvider>
      <Wizard />
    </SaveProvider>
  )
}

function Wizard() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const setup = useSetupState()
  const navigate = useNavigate()
  const params = useParams()
  const accepted = settings.general.terms_accepted_at !== null
  const [agreed, setAgreed] = useState(accepted)
  const heading = useRef<HTMLHeadingElement>(null)

  const index = STEPS.indexOf(params.step as Step)
  const step = STEPS[index]
  const opened = useRef(step)
  useEffect(() => {
    // Tell screen readers about the new step, but leave the focus alone at the start.
    if (opened.current && opened.current !== step) heading.current?.focus()
    opened.current = step
  }, [step])

  if (!step) return <Navigate to={`/welcome/${accepted ? 'youtube' : 'language'}`} replace />
  if (!accepted && index > STEPS.indexOf('terms')) return <Navigate to="/welcome/terms" replace />

  const goTo = (target: number) => void navigate(`/welcome/${STEPS[target]}`)
  const next = () => {
    const onward = () => goTo(index + 1)
    if (step === 'done') save({ general: { onboarding_done: true } })
    else if (step === 'terms' && !accepted) {
      save({ general: { terms_accepted_at: new Date().toISOString() } }, onward)
    } else if (step === 'language' && !settings.general.language) {
      save({ general: { language: setup.language } }, onward)
    } else onward()
  }

  const addVideo = () => {
    // The app itself, which opens next, reads this.
    void navigate('/welcome/done', { replace: true, state: ADD_VIDEO })
    save({ general: { onboarding_done: true } })
  }

  const skippable = (step === 'youtube' && !setup.youtube) || (step === 'speech' && !setup.speech) || (step === 'channel' && !setup.channel)
  const nextLabel =
    step === 'done'
      ? t('onboarding.finish')
      : step === 'terms' && !accepted
        ? t('onboarding.accept')
        : t(skippable ? 'onboarding.skip' : 'onboarding.next')

  return (
    <div className="grid h-full grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="border-r border-line bg-surface p-6">
        <p className="font-display text-lg font-bold">{t('app.name')}</p>
        <ol className="mt-10 grid gap-4" aria-label={t('onboarding.steps')}>
          {STEPS.map((item, position) => (
            <li
              key={item}
              aria-current={item === step ? 'step' : undefined}
              className={`flex items-center gap-3 text-sm ${item === step ? 'font-semibold' : 'text-muted'}`}
            >
              <span
                aria-hidden="true"
                className={`grid size-6 shrink-0 place-items-center rounded-full border text-xs tabular-nums ${
                  item === step
                    ? 'border-accent bg-accent text-on-accent'
                    : position < index
                      ? 'border-accent text-text'
                      : 'border-line'
                }`}
              >
                {position < index ? '✓' : position + 1}
              </span>
              {t(`onboarding.${item}.step`)}
            </li>
          ))}
        </ol>
      </aside>
      <div className="grid min-h-0 grid-rows-[minmax(0,1fr)_auto]">
        <main key={step} className="overflow-y-auto">
          <div className="mx-auto grid max-w-2xl grid-cols-1 gap-6 px-8 py-10">
            <header>
              <h1
                ref={heading}
                tabIndex={-1}
                className="font-display text-2xl font-bold outline-none!"
              >
                {t(`onboarding.${step}.title`)}
              </h1>
              <p className="mt-2 text-sm text-muted">{t(`onboarding.${step}.intro`)}</p>
            </header>
            {step === 'language' && <Language />}
            {step === 'terms' && (
              <Terms
                acceptedAt={settings.general.terms_accepted_at}
                agreed={agreed}
                onAgree={setAgreed}
              />
            )}
            {step === 'youtube' && <Youtube />}
            {step === 'channel' && <Channel />}
            {step === 'ai' && <AiMethod />}
            {step === 'speech' && <SpeechModels />}
            {step === 'done' && <Done setup={setup} />}
          </div>
        </main>
        <footer className="border-t border-line bg-bg">
          <div className="mx-auto flex max-w-2xl gap-2 px-8 py-4">
            {index > 0 && (
              <Button variant="quiet" onClick={() => goTo(index - 1)}>
                {t('onboarding.back')}
              </Button>
            )}
            <Button
              className="ml-auto"
              variant={skippable || step === 'done' ? 'secondary' : 'primary'}
              disabled={step === 'terms' && !agreed}
              onClick={next}
            >
              {nextLabel}
            </Button>
            {step === 'done' && (
              <Button variant="primary" onClick={addVideo}>
                {t('onboarding.add_video')}
              </Button>
            )}
          </div>
        </footer>
      </div>
    </div>
  )
}
