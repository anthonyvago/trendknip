import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { pickFile } from '../../api/bridge'
import { attachSubtitles, useStartJob, type Job, type Source } from '../../api/projects'
import { useSettings } from '../../api/settings'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AiNotice, noticeFor } from '../settings/AiNotice'
import { methodName } from './method'

/**
 * The one place that starts an analysis. Anything a source needs before that, such
 * as the choice of rights, belongs here.
 */
export function StartAnalysis({
  source,
  onStarted,
}: {
  source: Source
  onStarted: (job: Job) => void
}) {
  const { t } = useI18n()
  const settings = useSettings()
  const start = useStartJob()
  const subtitles = useMutation({
    mutationFn: async () => {
      const path = await pickFile([{ name: t('projects.subtitles'), extensions: ['srt'] }])
      return path && attachSubtitles(source.id, path).then(() => path)
    },
  })
  const method = settings.data?.active_provider
  const notice = noticeFor(start.error)
  const run = () => start.mutate(source.id, { onSuccess: onStarted })

  return (
    <div className="grid gap-5 text-sm">
      {method && (
        <div>
          <p className="font-medium">{methodName(method, t)}</p>
          <p className="mt-1 text-muted">
            {t(method === 'quick' ? 'projects.method.quick.help' : 'projects.method.ai.help')}{' '}
            <Link to="/settings/ai" className="text-text underline underline-offset-2">
              {t('projects.method.change')}
            </Link>
          </p>
        </div>
      )}
      <div className="flex items-start justify-between gap-4 border-t border-line pt-4">
        <div>
          <p className="font-medium">{t('projects.subtitles')}</p>
          <p className="mt-1 text-muted" role="status">
            {t(subtitles.data ? 'projects.subtitles.added' : 'projects.subtitles.help')}
          </p>
        </div>
        <Button
          className="shrink-0"
          disabled={subtitles.isPending}
          onClick={() => subtitles.mutate()}
        >
          {t('projects.subtitles.choose')}
        </Button>
      </div>
      <ErrorNote error={subtitles.error ?? (notice ? null : start.error)} />
      <Button
        variant="primary"
        className="justify-self-end"
        disabled={start.isPending || subtitles.isPending}
        onClick={run}
      >
        {t('projects.start')}
      </Button>
      {notice && <AiNotice provider={notice} onCancel={start.reset} onAccepted={run} />}
    </div>
  )
}
