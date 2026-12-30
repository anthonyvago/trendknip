import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { useApprovedClips, type Publication } from '../api/publish'
import { useSettings } from '../api/settings'
import { Button, PageHeader } from '../components/ui'
import { Calendar } from '../features/publish/Calendar'
import { Compose } from '../features/publish/Compose'
import { dayKey, parseDay } from '../features/publish/dates'
import { useDraft } from '../features/publish/draft'
import { NotConnected } from '../features/publish/NotConnected'
import { PublishError } from '../features/publish/parts'
import { momentOf } from '../features/publish/PublicationCard'
import { Results } from '../features/publish/Results'
import { useI18n } from '../i18n'

/**
 * `/publish?clips=<id,id>` starts with those clips.
 * `/publish?view=calendar&day=2027-01-15` opens the calendar on a day.
 */
export function Publish() {
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const [draft, update] = useDraft()
  const [started, setStarted] = useState<Publication[] | null>(null)
  const settings = useSettings()
  const clips = useApprovedClips()
  const connected = settings.data?.keys_present.postiz_api_key === true
  const showCalendar = params.get('view') === 'calendar'
  const requested = params.get('clips')

  useEffect(() => {
    if (requested === null) return
    update(() => ({ clipIds: [...new Set(requested.split(',').filter(Boolean))] }))
    setStarted(null)
    // The choice now lives in the draft, where the user can change it.
    setParams({}, { replace: true })
  }, [requested, setParams, update])

  const openDay = (day: Date) =>
    setParams({ view: 'calendar', day: dayKey(day) }, { replace: showCalendar })

  const prepare = () => {
    if (clips.isPending || requested !== null)
      return <p className="text-sm text-muted">{t('publish.clips.loading')}</p>
    if (!clips.data)
      return (
        <PublishError error={clips.error}>
          <Button onClick={() => void clips.refetch()}>{t('publish.retry')}</Button>
        </PublishError>
      )
    if (started)
      return (
        <Results
          started={started}
          onShowCalendar={(publication) =>
            openDay(publication ? momentOf(publication) : new Date())
          }
          onNext={() => setStarted(null)}
        />
      )
    return (
      <Compose approved={clips.data} draft={draft} update={update} onStarted={setStarted} />
    )
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-6 p-6">
      <PageHeader title={t('publish.title')}>
        {connected && (
          <nav aria-label={t('publish.views')} className="flex gap-1 rounded-tk bg-surface p-1">
            <Link
              to="/publish"
              aria-current={showCalendar ? undefined : 'page'}
              className={`nav-link ${showCalendar ? '' : 'active'}`}
            >
              {t('publish.view.prepare')}
            </Link>
            <Link
              to="/publish?view=calendar"
              aria-current={showCalendar ? 'page' : undefined}
              className={`nav-link ${showCalendar ? 'active' : ''}`}
            >
              {t('publish.view.calendar')}
            </Link>
          </nav>
        )}
      </PageHeader>
      {!connected && settings.data && <NotConnected approved={clips.data} />}
      {connected && (
        <>
          {/* Stays in place behind the calendar, so results and open fields are kept. */}
          <div hidden={showCalendar}>{prepare()}</div>
          {showCalendar && (
            <Calendar day={parseDay(params.get('day') ?? '') ?? new Date()} onDay={openDay} />
          )}
        </>
      )}
    </div>
  )
}
