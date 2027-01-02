import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { pickFile } from '../../api/bridge'
import { ApiError } from '../../api/client'
import { checkLink, type LinkVideo } from '../../api/links'
import {
  importSource,
  isActive,
  useJobs,
  useRefreshProjects,
  VIDEO_EXTENSIONS,
  type Job,
  type Source,
} from '../../api/projects'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { formatBytes, formatDuration } from '../../app/format'
import { Button, Dialog, ErrorNote, Field, ProgressBar, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AnalysisSteps } from '../rights/AnalysisSteps'
import { fromLink } from '../rights/newVideo'
import { ImportConsent, importsOn } from '../settings/ImportConsent'
import { completeLink } from './url'

type Step =
  | { name: 'link' }
  /** The module that fetches videos is off. */
  | { name: 'consent' }
  | { name: 'video'; video: LinkVideo }
  /** A file from the user's own computer instead of the link. */
  | { name: 'file'; source: Source }

/** Another link is needed; a file does not answer the question. */
const LINK_PROBLEMS = [
  'bad_link',
  'link_is_playlist',
  'link_busy',
  'busy',
  'site_unreachable',
  'offline',
  'backend_unreachable',
]

// A visit to the settings closes the dialog. Coming back must not look the video up again.
const found = new Map<string, LinkVideo>()

/** From a pasted link to a running analysis, in one dialog. */
export function LinkDialog({
  link: initial,
  onLinkChange,
  onClose,
}: {
  link: string
  /** Remember the link, so the dialog can open again with it. */
  onLinkChange: (link: string) => void
  onClose: () => void
}) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const settings = useSettings().data
  const update = useUpdateSettings()
  const refresh = useRefreshProjects()
  const [link, setLink] = useState(initial)
  const [step, setStep] = useState<Step>(() => {
    const video = found.get(initial)
    return video ? { name: 'video', video } : { name: 'link' }
  })
  const abort = useRef<AbortController | null>(null)
  useEffect(() => () => abort.current?.abort(), [])

  const check = useMutation({
    mutationFn: (url: string) => {
      abort.current = new AbortController()
      return checkLink(url, abort.current.signal)
    },
    onSuccess: (video, url) => {
      found.set(url, video)
      setStep({ name: 'video', video })
    },
    onError: (error) => {
      if (error instanceof ApiError && error.code === 'module_off') setStep({ name: 'consent' })
    },
  })
  const file = useMutation({
    mutationFn: async () => {
      const path = await pickFile([{ name: t('projects.files'), extensions: VIDEO_EXTENSIONS }])
      if (!path) return
      const source = await importSource(path, { again: true })
      await refresh()
      setStep({ name: 'file', source })
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (check.isPending) return
    const url = completeLink(link)
    setLink(url)
    onLinkChange(url)
    file.reset()
    const imports = settings?.imports
    if (imports?.youtube_enabled && imports.youtube_consent_at) check.mutate(url)
    else setStep({ name: 'consent' })
  }
  const turnOn = () =>
    update.mutate(importsOn(), {
      onSuccess: () => {
        setStep({ name: 'link' })
        check.mutate(link)
      },
    })
  const backToLink = () => {
    found.delete(link)
    check.reset()
    setStep({ name: 'link' })
  }
  const field = useRef<HTMLFormElement>(null)
  /** Free for another link at once. Without a running lookup this closes the dialog. */
  const cancel = () => {
    if (!check.isPending) return onClose()
    abort.current?.abort()
    check.reset()
    field.current?.querySelector('input')?.select()
  }
  const jobs = useJobs().data
  const running =
    step.name === 'video' &&
    jobs?.some((job) => job.id === step.video.project_job_id && isActive(job))
  const showProject = (job: Job) => void navigate(`/projects/${job.id}`)

  const fileButton = (
    <Button busy={file.isPending} onClick={() => file.mutate()}>
      {t('rights.file.choose')}
    </Button>
  )
  const code = check.error instanceof ApiError ? check.error.code : ''

  return (
    <Dialog title={t('links.title')} onClose={onClose}>
      {step.name === 'link' && (
        <form ref={field} onSubmit={submit} className="grid grid-cols-1 gap-4">
          <Field label={t('links.link')} help={t('links.link.help')}>
            {(props) => (
              <TextInput
                {...props}
                data-autofocus
                autoFocus
                required
                inputMode="url"
                autoComplete="off"
                spellCheck={false}
                placeholder="https://"
                value={link}
                readOnly={check.isPending}
                onChange={(event) => {
                  setLink(event.target.value)
                  if (check.error) check.reset()
                }}
              />
            )}
          </Field>
          <div role="status" className="grid gap-2 empty:hidden">
            {check.isPending && (
              <>
                <p className="text-muted">{t('links.checking')}</p>
                <ProgressBar value={null} label={t('links.checking')} />
              </>
            )}
          </div>
          {code !== 'module_off' && (
            <ErrorNote error={check.error}>{!LINK_PROBLEMS.includes(code) && fileButton}</ErrorNote>
          )}
          <ErrorNote error={file.error} />
          <div className="flex flex-wrap justify-end gap-2">
            <Button onClick={cancel}>{t('links.cancel')}</Button>
            <Button type="submit" variant="primary" disabled={!link.trim()} busy={check.isPending}>
              {t('links.check')}
            </Button>
          </div>
        </form>
      )}

      {step.name === 'consent' && (
        <Part title={t('settings.imports.consent.title')}>
          <p>{t('links.module_off')}</p>
          <ImportConsent />
          <p>{t('links.terms_elsewhere')}</p>
          <ErrorNote error={update.error ?? file.error} />
          <div className="flex flex-wrap justify-end gap-2">
            {fileButton}
            <Button variant="primary" busy={update.isPending} onClick={turnOn}>
              {t('settings.imports.consent.accept')}
            </Button>
          </div>
        </Part>
      )}

      {step.name === 'video' && (
        <Part title={step.video.title}>
          <VideoFacts video={step.video} />
          <button
            type="button"
            className="cursor-pointer justify-self-start rounded-tk text-xs underline hover:text-text"
            onClick={backToLink}
          >
            {t('links.other')}
          </button>
          {step.video.project_job_id && (
            <p>
              {t('rights.project')}{' '}
              <Link
                to={`/projects/${step.video.project_job_id}`}
                className="font-medium underline"
              >
                {t('rights.project.open')}
              </Link>
            </p>
          )}
          {/* Not a second analysis next to the one that is running. */}
          {!running && (
            <AnalysisSteps video={fromLink(step.video)} onStarted={showProject}>
              {!step.video.is_youtube && (
                <p className="text-xs text-muted">{t('links.terms', { site: step.video.site })}</p>
              )}
            </AnalysisSteps>
          )}
        </Part>
      )}

      {step.name === 'file' && (
        <Part title={step.source.title}>
          <AnalysisSteps
            source={step.source}
            suggestedCredit={`"${step.source.title}" | ${link}`}
            onStarted={showProject}
          />
        </Part>
      )}
    </Dialog>
  )
}

/** A step that replaces the one before it. The keyboard and screen readers start at its title. */
function Part({ title, children }: { title: string; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => heading.current?.focus(), [])
  return (
    <div className="grid grid-cols-1 gap-4">
      <h3 ref={heading} tabIndex={-1} className="text-base font-semibold wrap-anywhere outline-none!">
        {title}
      </h3>
      {children}
    </div>
  )
}

function VideoFacts({ video }: { video: LinkVideo }) {
  const { t, language } = useI18n()
  const facts = [
    video.channel,
    video.site,
    video.duration_s && formatDuration(video.duration_s),
    video.estimated_bytes &&
      t('links.size', { size: formatBytes(video.estimated_bytes, language) }),
  ].filter(Boolean)
  return (
    <div className="-mt-3 grid grid-cols-1 gap-1 text-muted">
      <p className="wrap-anywhere">{facts.join(' · ')}</p>
      {!video.duration_s && <p>{t('links.length_unknown')}</p>}
      {!video.estimated_bytes && <p>{t('links.size_unknown')}</p>}
    </div>
  )
}
