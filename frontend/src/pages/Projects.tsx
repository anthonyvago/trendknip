import { useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { pickFile } from '../api/bridge'
import { GENERATED } from '../api/generate'
import { isActive, useJobs, useSources, VIDEO_EXTENSIONS, type Job, type Source } from '../api/projects'
import { useRememberedScroll } from '../app/useRememberedScroll'
import { Button, Dialog, EmptyState, ErrorNote, PageHeader, ProgressBar } from '../components/ui'
import { LinkDialog } from '../features/links/LinkDialog'
import { useLinkDialog, usePastedLink } from '../features/links/useLinkDialog'
import { DeleteProject } from '../features/projects/DeleteProject'
import { DropZone } from '../features/projects/DropZone'
import { FindAgain } from '../features/projects/FindAgain'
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
  const [again, setAgain] = useState<Source | null>(null)
  const [deleting, setDeleting] = useState<Source | null>(null)
  const list = useRef<HTMLUListElement>(null)
  useRememberedScroll('projects', list, Boolean(sources.data && jobs.data))
  const { add, adding, failure } = useAddVideos((added) => {
    if (added.length === 1) setStarting(added[0]!)
  })

  const linkDialog = useLinkDialog()
  usePastedLink(linkDialog.open)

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

  // Newest first, so the first of each is the latest analysis.
  const jobsOf = useMemo(() => {
    const perSource = new Map<string, Job[]>()
    for (const job of jobs.data ?? []) {
      perSource.set(job.source_id, [...(perSource.get(job.source_id) ?? []), job])
    }
    return (source: Source) => perSource.get(source.id) ?? []
  }, [jobs.data])
  const addButtons = (
    <>
      <Button variant="primary" busy={adding !== null} onClick={() => void choose()}>
        {t('projects.add')}
      </Button>
      <Button onClick={() => linkDialog.open()}>{t('links.paste')}</Button>
    </>
  )

  return (
    <DropZone onDrop={(files) => void add(files)}>
      <div className="mx-auto grid max-w-4xl gap-6 p-8">
        <PageHeader title={t('nav.projects')} intro={t('projects.intro')}>
          {sources.data?.length ? addButtons : null}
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
            {addButtons}
          </EmptyState>
        )}
        {sources.data && sources.data.length > 0 && (
          <p className="-mb-3 text-sm text-muted">
            {t('projects.count', { count: sources.data.length })}
          </p>
        )}
        {sources.data && jobs.data && (
          <ul ref={list} className="grid gap-3" aria-label={t('projects.list')}>
            {sources.data.map((source) => (
              <ProjectRow
                key={source.id}
                source={source}
                jobs={jobsOf(source)}
                canGoFirst={jobs.data.filter(isActive).length > 1}
                onStart={() => setStarting(source)}
                onAgain={() => setAgain(source)}
                onDelete={() => setDeleting(source)}
              />
            ))}
          </ul>
        )}
      </div>
      {linkDialog.link !== null && (
        <LinkDialog
          link={linkDialog.link}
          onLinkChange={linkDialog.open}
          onClose={linkDialog.close}
        />
      )}
      {starting && (
        <Dialog title={starting.title} onClose={() => setStarting(null)}>
          <StartAnalysis
            source={starting}
            onStarted={(job) => void navigate(`/projects/${job.id}`)}
          />
        </Dialog>
      )}
      {again && <FindAgain source={again} onClose={() => setAgain(null)} />}
      {deleting && (
        <DeleteProject
          source={deleting}
          clipCount={jobsOf(deleting).reduce((sum, job) => sum + job.clip_count, 0)}
          generated={jobsOf(deleting).some(({ provider }) => provider === GENERATED)}
          onClose={() => setDeleting(null)}
        />
      )}
    </DropZone>
  )
}
