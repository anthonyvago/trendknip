import { useEffect, useRef, useState, type KeyboardEvent } from 'react'

import {
  useCalendar,
  useRefreshStatus,
  useWatchUntilOnline,
  type Publication,
} from '../../api/publish'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import {
  addDays,
  addMonths,
  dayKey,
  formatDay,
  formatPeriod,
  formatTime,
  monthDays,
  timeZoneName,
  weekDays,
} from './dates'
import { isByHand, isOnItsWay, momentOf, PublicationCard, statusKey } from './PublicationCard'
import { PublishError } from './parts'

type View = 'month' | 'week'

/** How many posts fit in a day of the month view. */
const MONTH_LIMIT = 2

const chipStyle = ({ status }: Publication) =>
  ({
    pending: 'border-dashed border-muted',
    uploaded: 'border-dashed border-muted',
    draft: 'border-dashed border-muted',
    scheduled: 'border-accent',
    published: 'border-good',
    failed: 'border-bad',
  })[status]

function Chip({ publication, view }: { publication: Publication; view: View }) {
  const { t, language } = useI18n()
  // A draft has no moment. It is listed on the day it was made.
  const isDraft = publication.status === 'draft'
  const label = isDraft
    ? t('publish.status.draft')
    : // The user only said the day.
      isByHand(publication)
      ? publication.channel_name
      : formatTime(momentOf(publication), language)
  return (
    <span className={`block border-l-2 pl-1.5 text-[0.6875rem] leading-snug min-[1100px]:text-xs ${chipStyle(publication)}`}>
      <span className="block truncate">
        <span className={isDraft ? 'text-muted italic' : 'tabular-nums'}>{label}</span>
        {view === 'month' && (
          <span className="hidden min-[1100px]:inline"> {publication.clip_title}</span>
        )}
      </span>
      {view === 'week' && (
        <>
          <span className="line-clamp-3 font-medium break-words">{publication.clip_title}</span>
          <span className="block truncate text-muted">{publication.channel_name}</span>
        </>
      )}
      {!isDraft && (
        <span className="block truncate text-muted">{t(statusKey(publication))}</span>
      )}
    </span>
  )
}

/** Moves the chosen day. Returns null for keys the calendar does not use. */
function moveDay(key: string, day: Date, view: View): Date | null {
  const week = weekDays(day)
  switch (key) {
    case 'ArrowLeft':
      return addDays(day, -1)
    case 'ArrowRight':
      return addDays(day, 1)
    case 'ArrowUp':
      return addDays(day, -7)
    case 'ArrowDown':
      return addDays(day, 7)
    case 'Home':
      return week[0]!
    case 'End':
      return week[6]!
    case 'PageUp':
      return view === 'month' ? addMonths(day, -1) : addDays(day, -7)
    case 'PageDown':
      return view === 'month' ? addMonths(day, 1) : addDays(day, 7)
    default:
      return null
  }
}

function Grid({
  view,
  day,
  onDay,
  byDay,
  arrival,
}: {
  view: View
  day: Date
  onDay: (day: Date) => void
  /** Changes when the user is sent here, and then takes the keyboard focus. */
  arrival: string | null
  byDay: Map<string, Publication[]>
}) {
  const { t, language } = useI18n()
  const grid = useRef<HTMLDivElement>(null)
  const movedByKey = useRef(false)
  const chosen = dayKey(day)
  const today = dayKey(new Date())
  const days = view === 'month' ? monthDays(day) : weekDays(day)
  const weeks = Array.from({ length: days.length / 7 }, (_, row) => days.slice(row * 7, row * 7 + 7))

  const focusChosen = () =>
    grid.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus()

  useEffect(() => {
    if (!movedByKey.current) return
    movedByKey.current = false
    focusChosen()
  }, [chosen])
  useEffect(() => {
    if (arrival !== null) focusChosen()
  }, [arrival])

  const onKeyDown = (event: KeyboardEvent) => {
    const next = moveDay(event.key, day, view)
    if (!next) return
    event.preventDefault()
    movedByKey.current = true
    onDay(next)
  }

  return (
    <div
      ref={grid}
      role="grid"
      aria-label={formatPeriod(view, day, language)}
      onKeyDown={onKeyDown}
      className="overflow-hidden rounded-tk border border-line"
    >
      <div role="row" className="grid grid-cols-7 bg-surface">
        {weekDays(day).map((date) => (
          <span
            key={date.getDay()}
            role="columnheader"
            className="px-2 py-1.5 text-xs font-medium text-muted"
          >
            {date.toLocaleDateString(language, { weekday: 'short' })}
          </span>
        ))}
      </div>
      {weeks.map((week) => (
        <div key={dayKey(week[0]!)} role="row" className="grid grid-cols-7 border-t border-line">
          {week.map((date) => {
            const key = dayKey(date)
            const posts = byDay.get(key) ?? []
            const shown = view === 'month' ? posts.slice(0, MONTH_LIMIT) : posts
            const outside = view === 'month' && date.getMonth() !== day.getMonth()
            return (
              <div
                key={key}
                role="gridcell"
                tabIndex={key === chosen ? 0 : -1}
                aria-selected={key === chosen}
                aria-current={key === today ? 'date' : undefined}
                onClick={() => onDay(date)}
                className={`grid min-w-0 cursor-pointer grid-cols-1 content-start gap-1.5 border-l border-line p-1.5 -outline-offset-2 first:border-l-0 max-[1100px]:p-1 hover:bg-surface ${
                  view === 'month' ? 'min-h-24' : 'min-h-80'
                } ${key === chosen ? 'bg-surface shadow-[inset_0_0_0_1px_var(--color-text)]' : ''}`}
              >
                <span className="sr-only">
                  {t('publish.calendar.day', {
                    day: formatDay(date, language),
                    count: posts.length,
                  })}
                </span>
                <span
                  aria-hidden
                  className={`grid size-6 place-items-center rounded-full text-xs tabular-nums ${
                    key === today ? 'bg-accent font-bold text-on-accent' : outside ? 'text-muted' : ''
                  }`}
                >
                  {date.getDate()}
                </span>
                {shown.map((publication) => (
                  <Chip key={publication.id} publication={publication} view={view} />
                ))}
                {posts.length > shown.length && (
                  <span className="text-xs text-muted">
                    {t('publish.calendar.more', { count: posts.length - shown.length })}
                  </span>
                )}
              </div>
            )
          })}
        </div>
      ))}
    </div>
  )
}

export function Calendar({
  day,
  onDay,
  connected,
  arrival,
}: {
  day: Date
  onDay: (day: Date) => void
  /** Without Postiz there is no status to ask for. */
  connected: boolean
  arrival: string | null
}) {
  const { t, language } = useI18n()
  const [view, setView] = useState<View>('month')
  const days = view === 'month' ? monthDays(day) : weekDays(day)
  const from = days[0]!.toISOString()
  const to = addDays(days.at(-1)!, 1).toISOString()
  const calendar = useCalendar(from, to)
  const { mutate: refresh, isPending: refreshing, error: refreshError } = useRefreshStatus()

  // The last known status shows at once, the current one follows from Postiz.
  useEffect(() => {
    if (connected) refresh({ from, to })
  }, [connected, refresh, from, to])

  useWatchUntilOnline(calendar.data?.some(isOnItsWay) ?? false)

  const byDay = new Map<string, Publication[]>()
  const publications = [...(calendar.data ?? [])].sort(
    // What happens at a moment comes before drafts, which wait for the user.
    (a, b) =>
      Number(a.status === 'draft') - Number(b.status === 'draft') ||
      momentOf(a).getTime() - momentOf(b).getTime(),
  )
  for (const publication of publications) {
    const key = dayKey(momentOf(publication))
    byDay.set(key, [...(byDay.get(key) ?? []), publication])
  }
  const chosen = byDay.get(dayKey(day)) ?? []
  const step = (key: 'PageUp' | 'PageDown') => onDay(moveDay(key, day, view)!)

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 aria-live="polite" className="mr-auto font-display text-lg font-semibold first-letter:uppercase">
          {formatPeriod(view, day, language)}
        </h2>
        <div role="group" aria-label={t('publish.calendar.range')} className="flex gap-1">
          {(['month', 'week'] as const).map((option) => (
            <Button
              key={option}
              variant={view === option ? 'secondary' : 'quiet'}
              aria-pressed={view === option}
              onClick={() => setView(option)}
            >
              {t(`publish.calendar.${option}`)}
            </Button>
          ))}
        </div>
        <div className="flex gap-1">
          <Button aria-label={t('publish.calendar.previous')} onClick={() => step('PageUp')}>
            ‹
          </Button>
          <Button onClick={() => onDay(new Date())}>{t('publish.calendar.today')}</Button>
          <Button aria-label={t('publish.calendar.next')} onClick={() => step('PageDown')}>
            ›
          </Button>
        </div>
        {connected && (
          <Button busy={refreshing} onClick={() => refresh({ from, to })}>
            {t(refreshing ? 'publish.calendar.refreshing' : 'publish.calendar.refresh')}
          </Button>
        )}
      </div>
      <PublishError error={calendar.error} />
      {refreshError && !calendar.error && (
        <PublishError error={refreshError}>
          <p className="text-muted">{t('publish.calendar.error')}</p>
        </PublishError>
      )}
      <div className="grid items-start gap-5 grid-cols-[minmax(0,1fr)_15rem] max-[56rem]:grid-cols-1 min-[1100px]:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="grid gap-2">
          <Grid view={view} day={day} onDay={onDay} byDay={byDay} arrival={arrival} />
          <p className="text-xs text-muted">
            {t('publish.calendar.zone', { zone: timeZoneName() })} {t('publish.calendar.keys')}
          </p>
        </div>
        <section aria-label={formatDay(day, language)} className="grid gap-3">
          <h3 className="font-semibold first-letter:uppercase">{formatDay(day, language)}</h3>
          {chosen.length === 0 && calendar.data && (
            <p className="text-sm text-muted">
              {t(publications.length ? 'publish.calendar.empty' : 'publish.calendar.empty.period')}
            </p>
          )}
          {chosen.map((publication) => (
            <PublicationCard
              key={publication.id}
              publication={publication}
              // The list itself is asked again after deleting.
              onDeleted={() => undefined}
            />
          ))}
        </section>
      </div>
    </div>
  )
}
