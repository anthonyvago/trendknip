import { Link } from 'react-router-dom'

import type { ApprovedClip } from '../../api/publish'
import { EmptyState } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ClipRow } from './ClipRow'
import { Step } from './parts'

/** Without Postiz the user can still save every clip as a file. */
export function NotConnected({ approved }: { approved: ApprovedClip[] | undefined }) {
  const { t } = useI18n()
  return (
    <div className="grid gap-5">
      <EmptyState title={t('publish.connect.title')} text={t('publish.connect.text')}>
        <Link to="/settings/postiz" className="btn btn-primary">
          {t('publish.connect.action')}
        </Link>
      </EmptyState>
      <Step title={t('publish.file.title')} help={t('publish.file.text')}>
        {approved?.length ? (
          <ul className="-my-2.5 divide-y divide-line">
            {approved.map((clip) => (
              <ClipRow key={clip.id} clip={clip} />
            ))}
          </ul>
        ) : (
          <div className="grid justify-items-start gap-3 text-sm">
            <p>{t('publish.file.none')}</p>
            <Link to="/projects" className="btn btn-secondary">
              {t('publish.file.projects')}
            </Link>
          </div>
        )}
      </Step>
    </div>
  )
}
