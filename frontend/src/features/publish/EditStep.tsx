import { useChannels, type ApprovedClip, type Problem, type Publication } from '../../api/publish'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ClipRow } from './ClipRow'
import { platformName } from './draft'
import { PublishError, Step, usePublishErrorText } from './parts'
import { useProblemText } from './problems'

/** What stays the same while a post is edited, and why it failed. */
export function EditStep({
  publication,
  clips,
  problems,
  onCancel,
}: {
  publication: Publication
  clips: ApprovedClip[]
  problems: Problem[]
  onCancel: () => void
}) {
  const { t } = useI18n()
  const errorText = usePublishErrorText()
  const problemText = useProblemText()
  const channels = useChannels()
  const { channel_name: channel, integration_id: channelId } = publication
  const known = channels.data?.some(({ id }) => id === channelId)
  const problemWith = (field: string) => {
    const problem = problems.find((other) => other.field === field)
    return problem && problemText(problem, channel)
  }
  const channelProblem =
    channels.data && !known
      ? problemText({ field: 'integration_id', code: 'channel_disabled' }, channel)
      : problemWith('integration_id')

  return (
    <Step
      title={t('publish.edit.title')}
      help={t('publish.edit.help')}
      action={
        <Button variant="quiet" onClick={onCancel}>
          {t('publish.edit.cancel')}
        </Button>
      }
    >
      {publication.status === 'failed' && (
        <div className="grid gap-1 rounded-tk border border-line px-4 py-3 text-sm">
          <p>{errorText(publication.error_code)}</p>
          {publication.error && <p className="break-words text-muted">{publication.error}</p>}
        </div>
      )}
      <ul>
        {clips.map((clip) => (
          <ClipRow key={clip.id} clip={clip} problem={problemWith('clip_id')} sending />
        ))}
      </ul>
      <p className="text-sm">
        <span className="font-medium">{channel}</span>
        <span className="text-muted"> · {platformName(publication.provider)}</span>
      </p>
      {channelProblem && <p className="text-xs text-bad">{channelProblem}</p>}
      <PublishError error={channels.error}>
        <Button busy={channels.isFetching} onClick={() => void channels.refetch()}>
          {t('publish.retry')}
        </Button>
      </PublishError>
    </Step>
  )
}
