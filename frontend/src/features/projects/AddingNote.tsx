import { Link } from 'react-router-dom'

import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useAddingText } from './useAddingText'
import { useAddVideos } from './useAddVideos'

/** Which file is being copied now, and what became of files that were not added. */
export function AddingNote() {
  const { t } = useI18n()
  const { add, adding, cancel, notAdded, dismiss } = useAddVideos()
  const text = useAddingText()
  return (
    <>
      {adding && (
        <div role="status" className="grid gap-2 text-sm">
          <p className="truncate">{text(adding)}</p>
          <ProgressBar value={adding.progress} label={text(adding)} />
          <div className="flex flex-wrap gap-2">
            <Button busy={adding.cancelling} onClick={() => cancel(false)}>
              {t(adding.total > adding.number ? 'projects.adding.skip' : 'projects.adding.cancel')}
            </Button>
            {adding.total > adding.number && (
              <Button busy={adding.cancelling} onClick={() => cancel(true)}>
                {t('projects.adding.cancel_all')}
              </Button>
            )}
          </div>
        </div>
      )}
      {notAdded.map(({ id, name, file, error, known }) => {
        const close = (
          <Button
            variant="quiet"
            aria-label={t('projects.not_added.close', { name })}
            onClick={() => dismiss(id)}
          >
            {t('projects.finished.dismiss')}
          </Button>
        )
        return known ? (
          <div
            key={id}
            role="status"
            className="grid gap-3 rounded-tk border border-line bg-surface px-4 py-3 text-sm"
          >
            <p className="wrap-anywhere">{t('projects.known', { name })}</p>
            <div className="flex flex-wrap gap-2">
              {known.jobId && (
                <Link to={`/projects/${known.jobId}`} className="btn btn-secondary">
                  {t('projects.known.open')}
                </Link>
              )}
              <Button
                onClick={() => {
                  dismiss(id)
                  add([file], true)
                }}
              >
                {t('projects.known.again')}
              </Button>
              {close}
            </div>
          </div>
        ) : (
          <div key={id} className="grid gap-1 text-sm">
            <p className="font-medium wrap-anywhere">{name}</p>
            <ErrorNote error={error}>{close}</ErrorNote>
          </div>
        )
      })}
    </>
  )
}
