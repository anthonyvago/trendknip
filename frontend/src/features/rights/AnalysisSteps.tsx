import { useState, type ReactNode } from 'react'

import type { Job, Source } from '../../api/projects'
import { FileStep } from './FileStep'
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
  const [withoutAi, setWithoutAi] = useState(false)
  const flow = useStartAnalysis(onStarted, undefined, true, undefined, withoutAi)
  const { pending, setPending, start, choose, resume } = flow
  const [returned, setReturned] = useState(false)

  if (pending?.step === 'file') {
    return (
      <FileStep
        source={pending.source}
        choose={choose}
        onBack={() => {
          choose.reset()
          setPending(null)
          setReturned(true)
        }}
      />
    )
  }
  return (
    <div className="grid grid-cols-1 gap-4">
      <RightsForm {...subject} takeFocus={returned} onConfirmed={start}>
        {children}
        <MethodNote withoutAi={withoutAi} onWithoutAi={setWithoutAi} />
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
