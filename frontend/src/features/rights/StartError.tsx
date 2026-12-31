import { useNavigate } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useUpdateSettings } from '../../api/settings'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'

/** Why an analysis did not start. Trouble with the AI comes with the two ways out. */
export function StartError({ error, onSolved }: { error: unknown; onSolved: () => void }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const returnState = useReturnState()
  const update = useUpdateSettings()
  const aboutAi = error instanceof ApiError && error.code.startsWith('ai_')

  return (
    <ErrorNote error={update.error ?? error}>
      {aboutAi && (
        <>
          <Button onClick={() => void navigate('/settings/ai', { state: returnState })}>
            {t('rights.ai_settings')}
          </Button>
          <Button
            busy={update.isPending}
            onClick={() => update.mutate({ active_provider: 'quick' }, { onSuccess: onSolved })}
          >
            {t('settings.next.without_ai')}
          </Button>
        </>
      )}
    </ErrorNote>
  )
}
