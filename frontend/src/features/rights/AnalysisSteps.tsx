import type { ReactNode } from 'react'

import type { FeedVideo } from '../../api/discover'
import type { Job, Source } from '../../api/projects'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { PendingDialogs } from './PendingDialogs'
import { RightsForm } from './RightsForm'
import { useStartAnalysis } from './useStartAnalysis'

/**
 * Everything between a video and a running analysis: the choice of rights, and then
 * whatever is missing for this video. The backend decides what that is.
 */
export function AnalysisSteps({
  onStarted,
  children,
  ...subject
}: {
  onStarted: (job: Job) => void
  /** Shown right above the button. */
  children?: ReactNode
} & ({ source: Source; video?: undefined } | { video: FeedVideo; source?: Source })) {
  const { t } = useI18n()
  const flow = useStartAnalysis(onStarted)
  const { pending, start, choose, resume } = flow

  if (pending?.step === 'file') {
    return (
      <div className="grid gap-4 text-sm">
        <p>{t('rights.file')}</p>
        <ErrorNote error={choose.error} />
        <Button
          variant="primary"
          disabled={choose.isPending}
          onClick={() => choose.mutate(pending.source)}
        >
          {t('rights.file.choose')}
        </Button>
      </div>
    )
  }
  return (
    <div className="grid gap-4">
      <RightsForm {...subject} onConfirmed={start}>
        {children}
      </RightsForm>
      {pending?.step !== 'confirm' && <ErrorNote error={resume.error ?? choose.error} />}
      <PendingDialogs flow={flow} />
    </div>
  )
}
