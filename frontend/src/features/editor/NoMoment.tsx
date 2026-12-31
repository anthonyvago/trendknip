import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import type { Job } from '../../api/projects'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { Button, EmptyState, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { FindAgain } from '../projects/FindAgain'
import { PendingDialogs } from '../rights/PendingDialogs'
import { useStartAnalysis } from '../rights/useStartAnalysis'
import { OwnClip } from './OwnClip'

/** The default. Shorter clips are possible, but seldom complete. */
const SHORTEST_S = 8

/** The search found nothing worth a clip. Says so, and what the user can do. */
export function NoMoment({ job }: { job: Job }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const [open, setOpen] = useState<'own' | 'again' | null>(null)
  const shortest = useSettings().data?.clips.min_duration_s ?? SHORTEST_S
  const update = useUpdateSettings()
  const flow = useStartAnalysis(
    (next) => void navigate(`/projects/${next.id}`),
    job.status === 'failed' ? job.id : undefined,
  )
  const { source } = job
  const searchShorter = async () => {
    if (!source) return
    await update.mutateAsync({ clips: { min_duration_s: SHORTEST_S } })
    await flow.resume.mutateAsync({ source, confirmLarge: false })
  }
  return (
    <>
      <EmptyState title={t('editor.empty.title')} text={t('editor.empty.text')}>
        {source && shortest > SHORTEST_S && (
          <div className="mb-2 grid w-full justify-items-center gap-2 text-sm">
            <p>{t('editor.empty.long', { seconds: shortest })}</p>
            <Button
              busy={update.isPending || flow.resume.isPending}
              // Both mutations keep their error, which shows below, also when this has gone.
              onClick={() => void searchShorter().catch(() => undefined)}
            >
              {t('editor.empty.search_shorter', { seconds: SHORTEST_S })}
            </Button>
          </div>
        )}
        <Button variant="primary" onClick={() => setOpen('own')}>
          {t('editor.own')}
        </Button>
        {job.source && (
          <Button onClick={() => setOpen('again')}>{t('editor.empty.method')}</Button>
        )}
        <Link to="/settings/clips" className="btn btn-secondary">
          {t('editor.empty.shorter')}
        </Link>
      </EmptyState>
      <ErrorNote error={update.error ?? flow.resume.error} />
      <PendingDialogs flow={flow} />
      {open === 'own' && <OwnClip job={job} onClose={() => setOpen(null)} />}
      {open === 'again' && job.source && (
        <FindAgain source={job.source} onClose={() => setOpen(null)} />
      )}
    </>
  )
}
