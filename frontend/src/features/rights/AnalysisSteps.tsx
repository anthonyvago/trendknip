import type { ReactNode } from 'react'

import type { Job, Source } from '../../api/projects'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { MethodNote } from './MethodNote'
import type { NewVideo } from './newVideo'
import { PendingDialogs } from './PendingDialogs'
import { RightsForm } from './RightsForm'
import { StartError } from './StartError'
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
  /** See RightsForm. */
  suggestedCredit?: string
} & ({ source: Source; video?: undefined } | { video: NewVideo; source?: Source })) {
  const { t } = useI18n()
  const flow = useStartAnalysis(onStarted)
  const { pending, start, choose, resume } = flow

  if (pending?.step === 'file') {
    return (
      <div className="grid gap-4 text-sm">
        <p>{t('rights.file')}</p>
        <StartError error={choose.error} onSolved={choose.reset} />
        <Button
          variant="primary"
          busy={choose.isPending}
          onClick={() => choose.mutate(pending.source)}
        >
          {t('rights.file.choose')}
        </Button>
      </div>
    )
  }
  return (
    <div className="grid grid-cols-1 gap-4">
      <RightsForm {...subject} onConfirmed={start}>
        {children}
        <MethodNote />
      </RightsForm>
      {pending?.step !== 'confirm' && (
        <StartError
          error={resume.error ?? choose.error}
          onSolved={() => {
            resume.reset()
            choose.reset()
          }}
        />
      )}
      <PendingDialogs flow={flow} />
    </div>
  )
}
