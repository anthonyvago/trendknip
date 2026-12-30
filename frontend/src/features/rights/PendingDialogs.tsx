import { AiNotice } from '../settings/AiNotice'
import { LargeVideo } from './LargeVideo'
import type { AnalysisFlow } from './useStartAnalysis'

/** The questions of `useStartAnalysis` that are asked in a dialog. */
export function PendingDialogs({ flow }: { flow: AnalysisFlow }) {
  const { pending, setPending, resume } = flow
  const close = () => setPending(null)

  if (pending?.step === 'confirm') {
    return (
      <LargeVideo
        estimate={pending.estimate}
        busy={resume.isPending}
        error={resume.error}
        onCancel={close}
        onConfirm={() => resume.mutate({ source: pending.source, confirmLarge: true })}
      />
    )
  }
  if (pending?.step === 'notice') {
    return (
      <AiNotice
        provider={pending.provider}
        onCancel={close}
        onAccepted={() => {
          close()
          resume.mutate(pending)
        }}
      />
    )
  }
  return null
}
