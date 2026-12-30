import { useEffect, useRef, useState } from 'react'

import { isBusy, usePublications, type Publication } from '../../api/publish'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { PublicationCard } from './PublicationCard'

/** What became of each post that was just sent. */
export function Results({
  started,
  onShowCalendar,
  onNext,
}: {
  started: Publication[]
  onShowCalendar: (publication: Publication | undefined) => void
  onNext: () => void
}) {
  const { t } = useI18n()
  const heading = useRef<HTMLHeadingElement>(null)
  const [deleted, setDeleted] = useState<string[]>([])
  const publications = usePublications(started.filter(({ id }) => !deleted.includes(id)))
  const failed = publications.filter(({ status }) => status === 'failed').length

  // The form is gone, so tell screen readers and the keyboard where to continue.
  useEffect(() => heading.current?.focus(), [])

  const summary = () => {
    if (publications.some(isBusy)) return t('publish.results.busy')
    if (failed === 0) return t('publish.results.done')
    return failed === publications.length
      ? t('publish.results.all_failed')
      : t('publish.results.failed', { count: failed })
  }

  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 ref={heading} tabIndex={-1} className="font-display text-lg font-semibold">
            {t('publish.results.title')}
          </h2>
          {publications.length > 0 && (
            <p role="status" className="max-w-prose text-sm text-muted">
              {summary()}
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
              onDeleted={() => setDeleted((ids) => [...ids, publication.id])}
            />
          </li>
        ))}
      </ul>
    </div>
  )
}
