import { Link } from 'react-router-dom'

import type { ApprovedClip } from '../../api/publish'
import { useI18n } from '../../i18n'
import { ByHand } from './ByHand'
import { Step } from './parts'

/** Everything works without Postiz, so that comes last. */
export function NotConnected({ approved }: { approved: ApprovedClip[] | undefined }) {
  const { t } = useI18n()
  return (
    <div className="grid grid-cols-1 gap-5">
      {approved && <ByHand approved={approved} />}
      <Step title={t('publish.connect.title')} help={t('publish.connect.text')}>
        <Link to="/settings/postiz" className="btn btn-secondary justify-self-start">
          {t('publish.connect.action')}
        </Link>
      </Step>
    </div>
  )
}
