import { useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { pickFiles } from '../api/bridge'
import { isActive, useJobs, useSources, VIDEO_EXTENSIONS, type Job, type Source } from '../api/projects'
import { useRememberedScroll } from '../app/useRememberedScroll'
import { Button, Dialog, EmptyState, ErrorNote, PageHeader } from '../components/ui'
import { LinkDialog } from '../features/links/LinkDialog'
import { useLinkDialog, usePastedLink } from '../features/links/useLinkDialog'
import { AddingNote } from '../features/projects/AddingNote'
import { BatchStart } from '../features/projects/BatchStart'
import { DeleteProject } from '../features/projects/DeleteProject'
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
  const { add, arrived, answered } = useAddVideos()

  const oneToStart = starting ?? (arrived?.length === 1 ? arrived[0]! : null)
  const closeStart = () => (starting ? setStarting(null) : answered())

  const linkDialog = useLinkDialog()
  usePastedLink(linkDialog.open)

  const choose = async () => {
    add(await pickFiles([{ name: t('projects.files'), extensions: VIDEO_EXTENSIONS }]))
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
      <Button variant="primary" onClick={() => void choose()}>
        {t('projects.add')}
      </Button>
      <Button onClick={() => linkDialog.open()}>{t('links.paste')}</Button>
    </>
  )

  return (
    <>
      <div className="mx-auto grid max-w-4xl gap-6 p-8">
        <PageHeader title={t('nav.projects')} intro={t('projects.intro')}>
          {sources.data?.length ? addButtons : null}
        </PageHeader>
        <AddingNote />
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
      {oneToStart && (
        <Dialog title={oneToStart.title} onClose={closeStart}>
          <StartAnalysis
            key={oneToStart.id}
            source={oneToStart}
            onStarted={(job) => {
              closeStart()
              void navigate(`/projects/${job.id}`)
            }}
          />
        </Dialog>
      )}
      {!starting && arrived && arrived.length > 1 && (
        <BatchStart key={arrived[0]!.id} sources={arrived} onClose={answered} />
      )}
      {again && <FindAgain source={again} onClose={() => setAgain(null)} />}
      {deleting && (
        <DeleteProject
          source={deleting}
          clipCount={jobsOf(deleting).reduce((sum, job) => sum + job.clip_count, 0)}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
