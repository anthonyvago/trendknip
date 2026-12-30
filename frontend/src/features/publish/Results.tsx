import { useEffect, useRef } from 'react'

import {
  isBusy,
  usePublications,
  useWatchUntilOnline,
  type Publication,
} from '../../api/publish'
import { Button } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { isOnItsWay, PublicationCard } from './PublicationCard'

/** What is certain at this moment. Accepted by Postiz is not the same as online. */
function summaryOf(publications: Publication[]): { key: MessageKey; count: number } {
  const count = (test: (publication: Publication) => boolean) => publications.filter(test).length
  const all = (status: Publication['status']) =>
    publications.every((publication) => publication.status === status)
  const failed = count(({ status }) => status === 'failed')
  if (publications.some(isBusy)) return { key: 'publish.results.busy', count: 0 }
  if (failed > 0) {
    const key = all('failed') ? 'publish.results.all_failed' : 'publish.results.failed'
    return { key, count: failed }
  }
  const sent = count(isOnItsWay)
  if (sent > 0) return { key: 'publish.results.sent', count: sent }
  if (all('draft')) return { key: 'publish.results.draft', count: 0 }
  if (all('published')) return { key: 'publish.results.published', count: 0 }
  return { key: 'publish.results.scheduled', count: 0 }
}

/** What became of each post that was just sent. */
export function Results({
  started,
  onDeleted,
  onShowCalendar,
  onNext,
}: {
  started: Publication[]
  onDeleted: (id: string) => void
  onShowCalendar: (publication: Publication | undefined) => void
  onNext: () => void
}) {
  const { t } = useI18n()
  const heading = useRef<HTMLHeadingElement>(null)
  const publications = usePublications(started)
  useWatchUntilOnline(publications.some(isOnItsWay))
  const summary = summaryOf(publications)

  // The form is gone, so tell screen readers and the keyboard where to continue.
  useEffect(() => heading.current?.focus(), [])

  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 ref={heading} tabIndex={-1} className="font-display text-lg font-semibold">
            {t('publish.results.title')}
          </h2>
          {publications.length > 0 && (
            <p role="status" className="max-w-prose text-sm text-muted">
              {t(summary.key, { count: summary.count })}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => onShowCalendar(publications[0])}>
            {t('publish.results.calendar')}
          </Button>
          <Button variant="primary" onClick={onNext}>
            {t('publish.results.next')}
          </Button>
        </div>
      </div>
      <ul className="grid grid-cols-[repeat(auto-fill,minmax(20rem,1fr))] items-start gap-4">
        {publications.map((publication) => (
          <li key={publication.id}>
            <PublicationCard
              publication={publication}
              onDeleted={() => {
                onDeleted(publication.id)
                heading.current?.focus()
              }}
            />
          </li>
        ))}
      </ul>
    </div>
  )
}
