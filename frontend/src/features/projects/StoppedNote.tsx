import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { retryJob, useRefreshProjects, type Job } from '../../api/projects'
import { Button, ErrorNote, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { nextStep } from './nextStep'

/** Several projects stopped for one reason: say it once, and try them together. */
export function StoppedNote({ code, jobs }: { code: string; jobs: Job[] }) {
  const { t } = useI18n()
  const text = useErrorText()
  const refresh = useRefreshProjects()
  const returnState = useReturnState()
  const retry = useMutation({
    mutationFn: async () => {
      try {
        for (const { id } of jobs) await retryJob(id)
      } finally {
        await refresh()
      }
    },
  })
  const { settings } = nextStep(code)
  return (
    <section
      aria-label={t('projects.stopped', { count: jobs.length })}
      className="grid gap-3 rounded-tk border border-bad px-4 py-3 text-sm"
    >
      <p>
        <span className="font-medium">{t('projects.stopped', { count: jobs.length })}</span>{' '}
        {text(code)}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" busy={retry.isPending} onClick={() => retry.mutate()}>
          {t('projects.stopped.retry')}
        </Button>
        {settings && (
          <Link to={`/settings/${settings}`} state={returnState} className="btn btn-secondary">
            {t('projects.settings')}
          </Link>
        )}
      </div>
      <ErrorNote error={retry.error} />
    </section>
  )
}
