import { Link } from 'react-router-dom'

import { useChannels, type Channel, type Problem } from '../../api/publish'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { canPostTo, platformName, toggled, type Draft, type UpdateDraft } from './draft'
import { PublishError, Step } from './parts'
import { useProblemText } from './problems'

function useReasonNotToPost() {
  const { t } = useI18n()
  return ({ supported, disabled, refresh_needed, provider }: Channel) => {
    if (!supported) return t('publish.channels.unsupported', { platform: platformName(provider) })
    if (disabled) return t('publish.channels.disabled')
    return refresh_needed ? t('publish.channels.reconnect') : null
  }
}

export function ChannelStep({
  draft,
  update,
  problems,
}: {
  draft: Draft
  update: UpdateDraft
  problems: Problem[]
}) {
  const { t } = useI18n()
  const problemText = useProblemText()
  const reasonNotToPost = useReasonNotToPost()
  const channels = useChannels()

  return (
    <Step
      title={t('publish.channels.title')}
      help={t('publish.channels.help')}
      action={
        channels.data && (
          <Button
            variant="quiet"
            disabled={channels.isFetching}
            onClick={() => void channels.refetch()}
          >
            {t('publish.channels.refresh')}
          </Button>
        )
      }
    >
      {channels.isPending && (
        <p className="text-sm text-muted">{t('publish.channels.loading')}</p>
      )}
      <PublishError error={channels.error}>
        <Button onClick={() => void channels.refetch()}>{t('publish.retry')}</Button>
        <Link to="/settings/postiz" className="btn btn-quiet">
          {t('publish.connect.action')}
        </Link>
      </PublishError>
      {channels.data?.length === 0 && <p className="text-sm">{t('publish.channels.none')}</p>}
      <ul className="grid grid-cols-[repeat(auto-fill,minmax(14rem,1fr))] gap-2">
        {channels.data?.map((channel) => {
          const reason = reasonNotToPost(channel)
          const problem = problems.find(
            (p) => p.field === 'integration_id' && p.channelId === channel.id,
          )
          return (
            <li key={channel.id}>
              <label
                className={`flex h-full items-start gap-3 rounded-tk border px-3 py-2.5 ${
                  reason
                    ? 'border-line border-dashed'
                    : 'cursor-pointer border-line has-checked:border-accent'
                }`}
              >
                <input
                  type="checkbox"
                  className="mt-0.5 size-4 shrink-0 accent-accent"
                  checked={canPostTo(channel) && draft.channelIds.includes(channel.id)}
                  disabled={reason !== null}
                  aria-invalid={problem !== undefined}
                  onChange={() =>
                    update(({ channelIds }) => ({ channelIds: toggled(channelIds, channel.id) }))
                  }
                />
                <span className="min-w-0 text-sm">
                  <span className="block truncate font-medium">{channel.name}</span>
                  <span className="block text-xs text-muted">{platformName(channel.provider)}</span>
                  {reason && <span className="mt-1 block text-xs">{reason}</span>}
                  {problem && (
                    <span className="mt-1 block text-xs text-bad">
                      {problemText(problem, channel.name)}
                    </span>
                  )}
                </span>
              </label>
            </li>
          )
        })}
      </ul>
    </Step>
  )
}
