import { useNavigate } from 'react-router-dom'

import { useUpdateSettings } from '../../api/settings'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'
import { isAboutAi } from './startFailed'

/** Why an analysis did not start. Trouble with the AI comes with the two ways out. */
export function StartError({ error, onSolved }: { error: unknown; onSolved: () => void }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const returnState = useReturnState()
  const update = useUpdateSettings()

  return (
    <ErrorNote error={update.error ?? error}>
      {isAboutAi(error) && (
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
