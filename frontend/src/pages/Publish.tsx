import { useEffect, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'

import { useApprovedClips, type Publication } from '../api/publish'
import { useSettings } from '../api/settings'
import { ExportFolder } from '../components/ExportFolder'
import { Button, PageHeader } from '../components/ui'
import { ByHand } from '../features/publish/ByHand'
import { Calendar } from '../features/publish/Calendar'
import { Compose } from '../features/publish/Compose'
import { dayKey, parseDay } from '../features/publish/dates'
import { useDraft } from '../features/publish/draft'
import { EditPost } from '../features/publish/EditPost'
import { FiguresView } from '../features/publish/FiguresView'
import { NotConnected } from '../features/publish/NotConnected'
import { PublishError } from '../features/publish/parts'
import { momentOf } from '../features/publish/PublicationCard'
import { Results } from '../features/publish/Results'
import { useI18n } from '../i18n'

const VIEWS = [
  { name: null, label: 'publish.view.prepare' },
  { name: 'hand', label: 'publish.view.hand' },
  { name: 'calendar', label: 'publish.view.calendar' },
  { name: 'results', label: 'publish.view.results' },
] as const

/**
 * `/publish?clips=<id,id>` starts with those clips.
 * `/publish?view=calendar&day=2027-01-15` opens the calendar on a day.
 * `/publish?view=hand` is for posting without Postiz. Without Postiz that is the first view.
 * `/publish?view=results` is for the figures of YouTube Studio, also without Postiz.
 * `/publish?edit=<id>` changes a post that was sent before.
 * With `focus` in the state, the screen takes the keyboard focus from what is gone.
 */
export function Publish() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const [draft, update] = useDraft()
  const [started, setStarted] = useState<Publication[] | null>(null)
  const [startsAgain, setStartsAgain] = useState(false)
  const { state, key } = useLocation()
  const settings = useSettings()
  const { clips, error, retry } = useApprovedClips()
  const connected = settings.data?.keys_present.postiz_api_key === true
  const view = params.get('view')
  const showResults = view === 'results'
  const showCalendar = view === 'calendar'
  const showHand = connected && view === 'hand'
  const shown = showResults || showCalendar || showHand ? view : null
  const requested = params.get('clips')
  const edited = params.get('edit')

  useEffect(() => {
    if (requested === null) return
    update(() => ({ clipIds: [...new Set(requested.split(',').filter(Boolean))] }))
    setStarted(null)
    // The choice now lives in the draft, where the user can change it.
    setParams({}, { replace: true })
  }, [requested, setParams, update])

  const openDay = (day: Date, focus = false) =>
    setParams(
      { view: 'calendar', day: dayKey(day) },
      { replace: showCalendar, state: { focus } },
    )

  const closeEdit = (old: Publication, changed: Publication | null) => {
    const listed = started?.some(({ id }) => id === old.id)
    if (changed) {
      setStarted((all) =>
        listed ? all!.map((other) => (other.id === old.id ? changed : other)) : [changed],
      )
    }
    if (changed || listed) setParams({})
    else openDay(momentOf(old), true)
  }

  const prepare = () => {
    if (error && !clips)
      return (
        <PublishError error={error}>
          <Button onClick={() => void retry()}>{t('publish.retry')}</Button>
        </PublishError>
      )
    if (!clips || requested !== null)
      return <p className="text-sm text-muted">{t('publish.clips.loading')}</p>
    if (started)
      return (
        <Results
          // Starts again after an edit, so the focus goes to the result.
          key={started.map(({ id }) => id).join()}
          started={started}
          onDeleted={(id) => setStarted(started.filter((other) => other.id !== id))}
          onShowCalendar={(publication) =>
            openDay(publication ? momentOf(publication) : new Date(), true)
          }
          onNext={() => {
            setStarted(null)
            setStartsAgain(true)
          }}
        />
      )
    return (
      <Compose
        approved={clips}
        draft={draft}
        update={update}
        onStarted={setStarted}
        takeFocus={startsAgain}
      />
    )
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-6 p-6">
      <PageHeader title={t('publish.title')}>
        <nav aria-label={t('publish.views')} className="flex gap-1 rounded-tk bg-surface p-1">
          {VIEWS.filter(({ name }) => connected || name !== 'hand').map(({ name, label }) => {
            const isShown = name === shown
            return (
              <Link
                key={label}
                to={name ? `/publish?view=${name}` : '/publish'}
                aria-current={isShown ? 'page' : undefined}
                className={`nav-link ${isShown ? 'active' : ''}`}
              >
                {t(label)}
              </Link>
            )
          })}
        </nav>
      </PageHeader>
      {!showResults && edited === null && <ExportFolder label={t('publish.folder')} />}
      {showResults && <FiguresView />}
      {!connected && shown === null && settings.data && <NotConnected approved={clips} />}
      {showHand && clips && <ByHand approved={clips} />}
      {connected && (
        <>
          {/* Stays in place behind the calendar, so results and open fields are kept. */}
          <div hidden={shown !== null || edited !== null}>{prepare()}</div>
          {edited !== null && clips && (
            <EditPost id={edited} approved={clips} onClose={closeEdit} />
          )}
        </>
      )}
      {showCalendar && settings.data && (
        <Calendar
          day={parseDay(params.get('day') ?? '') ?? new Date()}
          onDay={openDay}
          connected={connected}
          arrival={(state as { focus?: boolean } | null)?.focus ? key : null}
        />
      )}
    </div>
  )
}
