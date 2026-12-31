import { ApiError } from '../../api/client'
import { useSettings, useUpdateSettings, type ProviderName, type Settings } from '../../api/settings'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { isOwnNetwork } from './validate'

export type AiService = Exclude<ProviderName, 'quick'>

/** Whether the user still has to read that text goes to this service (needs_notice in the backend). */
export function needsNotice(settings: Settings, name: ProviderName): name is AiService {
  if (name === 'quick' || settings.general.ai_notice_accepted.includes(name)) return false
  const address = settings.providers[name]?.base_url ?? null
  if (name === 'ollama') return address !== null && !isOwnNetwork(address)
  return name !== 'openai' || !isOwnNetwork(address)
}

/** The service to show the notice for, when the backend refused to start an analysis without it. */
export function noticeFor(error: unknown): AiService | null {
  return error instanceof ApiError && error.code === 'ai_notice_required'
    ? (error.data.provider as AiService)
    : null
}

/**
 * Tells that the text of a video goes to an AI service, and stores that the user
 * read it. Only after that does `onAccepted` run.
 */
export function AiNotice({
  provider,
  onAccepted,
  onCancel,
}: {
  provider: AiService
  onAccepted: () => void
  onCancel: () => void
}) {
  const { t } = useI18n()
  const accepted = useSettings().data?.general.ai_notice_accepted ?? []
  const update = useUpdateSettings()
  const accept = () =>
    update.mutate(
      { general: { ai_notice_accepted: [...new Set([...accepted, provider])] } },
      { onSuccess: onAccepted },
    )

  return (
    <Dialog
      title={t('settings.ai.notice.title')}
      onClose={onCancel}
      footer={
        <>
          <Button onClick={onCancel}>{t('settings.cancel')}</Button>
          <Button variant="primary" disabled={update.isPending} onClick={accept}>
            {t('settings.ai.notice.accept')}
          </Button>
        </>
      }
    >
      <p>{t('settings.ai.notice.text', { service: t(`settings.ai.service.${provider}`) })}</p>
      <p>{t('settings.ai.notice.people')}</p>
      {provider !== 'ollama' && <p className="text-muted">{t('settings.ai.notice.cost')}</p>}
      <ErrorNote error={update.error} />
    </Dialog>
  )
}
