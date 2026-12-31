import { useState } from 'react'
import { Link } from 'react-router-dom'

import type { Job } from '../../api/projects'
import { Button, EmptyState } from '../../components/ui'
import { useI18n } from '../../i18n'
import { FindAgain } from '../projects/FindAgain'
import { OwnClip } from './OwnClip'

/** The search found nothing worth a clip. Says so, and what the user can do. */
export function NoMoment({ job }: { job: Job }) {
  const { t } = useI18n()
  const [open, setOpen] = useState<'own' | 'again' | null>(null)
  return (
    <>
      <EmptyState title={t('editor.empty.title')} text={t('editor.empty.text')}>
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
      {open === 'own' && <OwnClip job={job} onClose={() => setOpen(null)} />}
      {open === 'again' && job.source && (
        <FindAgain source={job.source} onClose={() => setOpen(null)} />
      )}
    </>
  )
}
