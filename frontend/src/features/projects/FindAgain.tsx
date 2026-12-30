import { useNavigate } from 'react-router-dom'

import type { Source } from '../../api/projects'
import { Dialog } from '../../components/ui'
import { useI18n } from '../../i18n'
import { StartAnalysis } from './StartAnalysis'

/** Another analysis of a video that already has one. The earlier one stays as it is. */
export function FindAgain({ source, onClose }: { source: Source; onClose: () => void }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  return (
    <Dialog title={t('projects.again')} onClose={onClose}>
      <p>{t('projects.again.help')}</p>
      <StartAnalysis
        source={source}
        onStarted={(job) => {
          onClose()
          void navigate(`/projects/${job.id}`)
        }}
      />
    </Dialog>
  )
}
