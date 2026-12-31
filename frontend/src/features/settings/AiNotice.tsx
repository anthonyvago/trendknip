import { ApiError } from '../../api/client'
import { useSettings, useUpdateSettings, type ProviderName, type Settings } from '../../api/settings'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { isOwnNetwork } from './validate'

export type AiService = Exclude<ProviderName, 'quick'>

/** Whether the user still has to read that text goes to this server. */
export function needsNotice(settings: Settings, name: ProviderName): name is AiService {
  return name !== 'quick' && settings.ai_receivers[name].needs_notice
}

/** The service to show the notice for, when the backend refused to start an analysis without it. */
export function noticeFor(error: unknown): AiService | null {
  return error instanceof ApiError && error.code === 'ai_notice_required'
    ? (error.data.provider as AiService)
    : null
}

/**
 * Tells to which server the text of a video goes, and stores that the user read it.
 * Only after that does `onAccepted` run.
 */
export function AiNotice({
  provider,
  about = 'video',
  onAccepted,
  onCancel,
}: {
  provider: AiService
  /** What the user wanted to send. One answer counts for both kinds of text. */
  about?: 'video' | 'prompt'
  onAccepted: () => void
  onCancel: () => void
}) {
  const { t } = useI18n()
  const settings = useSettings().data
  const accepted = settings?.general.ai_notice_accepted ?? []
  // The user agrees to this server only. Another address asks again.
  const server = settings?.ai_receivers[provider].server ?? ''
  const host = server && new URL(server).host
  const custom = provider === 'ollama' || Boolean(settings?.providers[provider]?.base_url)
  const service = custom ? host : `${t(`settings.ai.service.${provider}`)} (${host})`
  const paid = provider !== 'ollama' && !(custom && isOwnNetwork(server))
  const update = useUpdateSettings()
  const accept = () =>
    update.mutate(
      { general: { ai_notice_accepted: [...new Set([...accepted, server])] } },
      { onSuccess: onAccepted },
    )

  return (
    <Dialog
      title={t(about === 'video' ? 'settings.ai.notice.title' : 'create.notice.title')}
      onClose={onCancel}
      footer={
        <>
          <Button onClick={onCancel}>{t('settings.cancel')}</Button>
          <Button variant="primary" busy={update.isPending} onClick={accept}>
            {t('settings.ai.notice.accept')}
          </Button>
        </>
      }
    >
      <p>{t(about === 'video' ? 'settings.ai.notice.text' : 'create.notice.text', { service })}</p>
      <p>{t('settings.ai.notice.people')}</p>
      {paid && <p className="text-muted">{t('settings.ai.notice.cost')}</p>}
      <ErrorNote error={update.error} />
    </Dialog>
  )
}
