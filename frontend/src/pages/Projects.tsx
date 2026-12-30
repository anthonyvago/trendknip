import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { pickFile } from '../api/bridge'
import { useJobs, useSources, VIDEO_EXTENSIONS, type Source } from '../api/projects'
import { Button, Dialog, EmptyState, ErrorNote, PageHeader, ProgressBar } from '../components/ui'
import { DeleteProject } from '../features/projects/DeleteProject'
import { DropZone } from '../features/projects/DropZone'
import { ProjectRow } from '../features/projects/ProjectRow'
import { StartAnalysis } from '../features/projects/StartAnalysis'
import { ADD_VIDEO, useAddVideos } from '../features/projects/useAddVideos'
import { useI18n } from '../i18n'

export function Projects() {
  const { t } = useI18n()
  const navigate = useNavigate()
  const sources = useSources()
  const jobs = useJobs()
  const [starting, setStarting] = useState<Source | null>(null)
  const [deleting, setDeleting] = useState<Source | null>(null)
  const { add, adding, failure } = useAddVideos((added) => {
    if (added.length === 1) setStarting(added[0]!)
  })

  const choose = async () => {
    const path = await pickFile([{ name: t('projects.files'), extensions: VIDEO_EXTENSIONS }])
    if (path) await add([path])
  }
  // Another screen sent the user here to add a video.
  const asked = useRef(useLocation().state === ADD_VIDEO)
  useEffect(() => {
    if (!asked.current) return
    asked.current = false
    void navigate('.', { replace: true, state: null })
    void choose()
  })

  // Newest first, so the first match is the latest analysis.
  const jobOf = (source: Source) => jobs.data?.find((job) => job.source_id === source.id)
  const addButton = (
    <Button variant="primary" busy={adding !== null} onClick={() => void choose()}>
      {t('projects.add')}
    </Button>
  )

  return (
    <DropZone onDrop={(files) => void add(files)}>
      <div className="mx-auto grid max-w-4xl gap-6 p-8">
        <PageHeader title={t('nav.projects')} intro={t('projects.intro')}>
          {sources.data?.length ? addButton : null}
        </PageHeader>
        {adding && (
          <div role="status" className="grid gap-2 text-sm">
            <p className="truncate">{t('projects.adding', { name: adding })}</p>
            <ProgressBar value={null} label={t('projects.adding', { name: adding })} />
          </div>
        )}
        {failure && (
          <div className="grid gap-1 text-sm">
            <p className="font-medium break-words">{failure.name}</p>
            <ErrorNote error={failure.error} />
          </div>
        )}
        <ErrorNote error={sources.error ?? jobs.error}>
          <Button onClick={() => void Promise.all([sources.refetch(), jobs.refetch()])}>
            {t('projects.reload')}
          </Button>
        </ErrorNote>
        {sources.data?.length === 0 && (
          <EmptyState title={t('projects.empty.title')} text={t('projects.empty.text')}>
            {addButton}
          </EmptyState>
        )}
        {sources.data && jobs.data && (
          <ul className="grid gap-3">
            {sources.data.map((source) => (
              <ProjectRow
                key={source.id}
                source={source}
                job={jobOf(source)}
                onStart={() => setStarting(source)}
                onDelete={() => setDeleting(source)}
              />
            ))}
          </ul>
        )}
      </div>
      {starting && (
        <Dialog title={starting.title} onClose={() => setStarting(null)}>
          <StartAnalysis
            source={starting}
            onStarted={(job) => void navigate(`/projects/${job.id}`)}
          />
        </Dialog>
      )}
      {deleting && (
        <DeleteProject
          source={deleting}
          clipCount={jobOf(deleting)?.clip_count ?? 0}
          onClose={() => setDeleting(null)}
        />
      )}
    </DropZone>
  )
}
