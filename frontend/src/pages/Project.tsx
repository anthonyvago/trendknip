import { Link, useParams } from 'react-router-dom'

import { useJob } from '../api/projects'
import { ErrorNote } from '../components/ui'
import { Editor } from '../features/editor/Editor'
import { Progress } from '../features/projects/Progress'
import { useI18n } from '../i18n'

/** One video: its progress first, and its clips once they are ready. */
export function Project() {
  const { t } = useI18n()
  const { jobId = '' } = useParams()
  const job = useJob(jobId)

  if (job.error) {
    return (
      <div className="mx-auto max-w-2xl p-8">
        <ErrorNote error={job.error}>
          <Link to="/projects" className="btn btn-secondary">
            {t('projects.back')}
          </Link>
        </ErrorNote>
      </div>
    )
  }
  if (!job.data) return null
  return job.data.status === 'done' ? (
    <Editor key={jobId} job={job.data} />
  ) : (
    <Progress key={jobId} job={job.data} />
  )
}
