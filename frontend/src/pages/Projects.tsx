import { useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { pickFiles } from '../api/bridge'
import { GENERATED } from '../api/generate'
import { isActive, useJobs, useSources, VIDEO_EXTENSIONS, type Job, type Source } from '../api/projects'
import { useRememberedScroll } from '../app/useRememberedScroll'
import { Button, Dialog, EmptyState, ErrorNote, PageHeader } from '../components/ui'
import { LinkDialog } from '../features/links/LinkDialog'
import { useLinkDialog, usePastedLink } from '../features/links/useLinkDialog'
import { AddingNote } from '../features/projects/AddingNote'
import { BatchStart } from '../features/projects/BatchStart'
import { DeleteProject } from '../features/projects/DeleteProject'
import { FindAgain } from '../features/projects/FindAgain'
import {
  FILTER_FROM,
  matches,
  projectState,
  type ProjectFilter,
} from '../features/projects/filter'
import { ProjectFilters } from '../features/projects/ProjectFilters'
import { ProjectRow } from '../features/projects/ProjectRow'
import { StartAnalysis } from '../features/projects/StartAnalysis'
import { stoppedTogether } from '../features/projects/stopped'
import { StoppedNote } from '../features/projects/StoppedNote'
import { ADD_VIDEO, takeWantedVideo, useAddVideos } from '../features/projects/useAddVideos'
import { useI18n } from '../i18n'

/** The filter stays during a visit to a project. */
let remembered: { search: string; filter: ProjectFilter } = { search: '', filter: 'all' }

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
    if (!takeWantedVideo() && !asked.current) return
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
  const [search, setSearch] = useState(remembered.search)
  const [filter, setFilter] = useState(remembered.filter)
  useEffect(() => {
    remembered = { search, filter }
  }, [search, filter])
  const all = sources.data ?? []
  const filtering = all.length >= FILTER_FROM
  const found = filtering && search.trim() ? all.filter((source) => matches(source, search)) : all
  const inFilter = (value: ProjectFilter) =>
    found.filter((source) => value === 'all' || projectState(jobsOf(source)[0]) === value)
  const shown = filtering ? inFilter(filter) : all
  const stopped = stoppedTogether(all.flatMap((source) => jobsOf(source).slice(0, 1)))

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
        {jobs.data && stopped.map((group) => <StoppedNote key={group.code} {...group} />)}
        {jobs.data && filtering && (
          <ProjectFilters
            search={search}
            onSearch={setSearch}
            filter={filter}
            onFilter={setFilter}
            counts={{
              all: found.length,
              busy: inFilter('busy').length,
              attention: inFilter('attention').length,
              ready: inFilter('ready').length,
            }}
          />
        )}
        {jobs.data && filtering && !shown.length && (
          <div className="grid justify-items-start gap-3 text-sm">
            <p role="status" className="text-muted">
              {t('projects.filter.nothing')}
            </p>
            <Button
              onClick={() => {
                setSearch('')
                setFilter('all')
              }}
            >
              {t('projects.filter.clear')}
            </Button>
          </div>
        )}
        {sources.data && jobs.data && (
          <ul ref={list} className="grid gap-3" aria-label={t('projects.list')}>
            {shown.map((source) => (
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
          generated={jobsOf(deleting).some(({ provider }) => provider === GENERATED)}
          clipCount={jobsOf(deleting).reduce((sum, job) => sum + job.clip_count, 0)}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
