import { useState } from 'react'

import { useCreations, type Creation } from '../api/create'
import { formatDateTime } from '../app/format'
import { Button, ErrorNote, PageHeader } from '../components/ui'
import { CreateTabs } from '../features/create/CreateTabs'
import { CreationView } from '../features/create/CreationView'
import { PromptForm } from '../features/create/PromptForm'
import { useI18n } from '../i18n'

/** Videos from a prompt: type a sentence, click once, and watch them appear. */
export function Create() {
  const { t, language } = useI18n()
  const creations = useCreations()
  const all = creations.data ?? []
  const [opened, setOpened] = useState<string[]>([])
  /** The one the user just asked for, to bring into view. */
  const [started, setStarted] = useState<string | null>(null)
  // The newest one is open, and any that is still busy.
  const isOpen = ({ id, status }: Creation, index: number) =>
    index === 0 || status === 'working' || opened.includes(id)
  const earlier = all.filter((creation, index) => !isOpen(creation, index))

  return (
    <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 p-8">
      <CreateTabs />
      <div className="grid max-w-3xl grid-cols-1 gap-5">
        <PageHeader title={t('nav.create')} intro={t('create.intro')} />
        <PromptForm creations={all} onStarted={({ id }) => setStarted(id)} />
      </div>
      <ErrorNote error={creations.error}>
        <Button onClick={() => void creations.refetch()}>{t('create.writer.again')}</Button>
      </ErrorNote>
      {all.filter(isOpen).map((creation) => (
        <CreationView key={creation.id} creation={creation} isNew={creation.id === started} />
      ))}
      {earlier.length > 0 && (
        <section
          aria-labelledby="earlier-creations"
          className="grid grid-cols-1 gap-2 border-t border-line pt-6"
        >
          <h2 id="earlier-creations" className="font-display font-semibold">
            {t('create.earlier_videos')}
          </h2>
          <ul className="grid grid-cols-1 divide-y divide-line">
            {earlier.map(({ id, prompt, videos, created_at }) => {
              const name = prompt || t('create.own_stories.short')
              return (
                <li key={id} className="flex items-center gap-4 py-2 text-sm">
                  <span className="min-w-0 flex-1 truncate">{name}</span>
                  <span className="shrink-0 text-xs text-muted">
                    {t('create.count', { count: videos.length })}
                    {' · '}
                    {formatDateTime(created_at, language)}
                  </span>
                  <Button
                    aria-label={t('create.show_name', { prompt: name })}
                    onClick={() => setOpened([...opened, id])}
                  >
                    {t('create.show')}
                  </Button>
                </li>
              )
            })}
          </ul>
        </section>
      )}
    </div>
  )
}
