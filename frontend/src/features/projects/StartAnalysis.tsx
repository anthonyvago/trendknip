import { useMutation } from '@tanstack/react-query'

import { pickFile } from '../../api/bridge'
import { attachSubtitles, type Job, type Source } from '../../api/projects'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AnalysisSteps } from '../rights/AnalysisSteps'

/** Starts the analysis of a project that has none yet, with an optional subtitle file. */
export function StartAnalysis({
  source,
  onStarted,
}: {
  source: Source
  onStarted: (job: Job) => void
}) {
  const { t } = useI18n()
  const subtitles = useMutation({
    mutationFn: async () => {
      const path = await pickFile([{ name: t('projects.subtitles'), extensions: ['srt'] }])
      return path && attachSubtitles(source.id, path).then(() => path)
    },
  })

  return (
    <AnalysisSteps source={source} onStarted={onStarted}>
      <div className="grid gap-4 border-t border-line pt-4 text-sm">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="font-medium">{t('projects.subtitles')}</p>
            <p className="mt-1 text-xs text-muted" role="status">
              {t(subtitles.data ? 'projects.subtitles.added' : 'projects.subtitles.help')}
            </p>
          </div>
          <Button
            className="shrink-0"
            busy={subtitles.isPending}
            onClick={() => subtitles.mutate()}
          >
            {t('projects.subtitles.choose')}
          </Button>
        </div>
        <ErrorNote error={subtitles.error} />
      </div>
    </AnalysisSteps>
  )
}
