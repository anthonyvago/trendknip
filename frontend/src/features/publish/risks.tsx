import { ApiError } from '../../api/client'
import { Button, Dialog } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'

export const codeOf = (error: unknown) => (error instanceof ApiError ? error.code : '')

/** What the user has to agree to, one risk at a time. The keys are error codes. */
const RISKS: Record<string, { title: MessageKey; text: MessageKey; action: MessageKey }> = {
  unknown_outcome: {
    title: 'publish.risk.unknown.title',
    text: 'publish.risk.unknown.text',
    action: 'publish.risk.unknown.action',
  },
  remote_missing: {
    title: 'publish.risk.missing.title',
    text: 'publish.risk.missing.text',
    action: 'publish.risk.missing.action',
  },
  date_in_past: {
    title: 'publish.confirm.title',
    text: 'publish.risk.late.text',
    action: 'publish.confirm.action.one',
  },
  not_confirmed: {
    title: 'publish.confirm.title',
    text: 'publish.risk.now.text',
    action: 'publish.confirm.action.one',
  },
}

export const isRisk = (error: unknown) => codeOf(error) in RISKS

export function RiskDialog({
  error,
  channel,
  onCancel,
  onAccept,
}: {
  /** An error for which `isRisk` holds. */
  error: unknown
  channel: string
  onCancel: () => void
  onAccept: (code: string) => void
}) {
  const { t } = useI18n()
  const code = codeOf(error)
  const risk = RISKS[code]!
  return (
    <Dialog
      // A new risk is a new question, with the focus on the safe answer again.
      key={code}
      title={t(risk.title)}
      onClose={onCancel}
      footer={
        <>
          <Button onClick={onCancel}>{t('publish.back')}</Button>
          <Button variant="danger" onClick={() => onAccept(code)}>
            {t(risk.action)}
          </Button>
        </>
      }
    >
      <p>{t(risk.text, { channel })}</p>
    </Dialog>
  )
}
