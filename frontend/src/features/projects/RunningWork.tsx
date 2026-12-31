import { Link } from 'react-router-dom'

import { isActive, useJobs } from '../../api/projects'
import { ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useAddVideos } from './useAddVideos'

/** What the app is doing with videos, in the menu of every screen. Leads to the projects. */
export function RunningWork() {
  const { t, language } = useI18n()
  const { adding, arrived } = useAddVideos()
  const jobs = useJobs().data ?? []
  const active = jobs.filter(isActive)
  const framing = jobs.reduce((sum, { framing: f }) => sum + (f ? f.total - f.done : 0), 0)
  const progress = active.reduce((sum, job) => sum + job.progress, 0) / (active.length || 1)
  const percent = progress.toLocaleString(language, { style: 'percent', maximumFractionDigits: 0 })

  const lines = [
    adding && {
      key: 'adding',
      text: t('projects.work.adding', { number: adding.number, total: adding.total }),
      short: `${adding.number}/${adding.total}`,
      bar: adding.progress,
    },
    !adding &&
      arrived && {
        key: 'arrived',
        text: t('projects.work.arrived', { count: arrived.length }),
        short: null,
        bar: undefined,
      },
    active.length > 0 && {
      key: 'busy',
      text: t('projects.work.busy', { count: active.length, percent }),
      short: percent,
      bar: progress,
    },
    framing > 0 && {
      key: 'framing',
      text: t('projects.work.framing', { count: framing }),
      short: null,
      bar: undefined,
    },
  ].filter((line) => line !== null && line !== false)

  if (!lines.length) return null
  return (
    <Link
      to="/projects"
      className="grid gap-2 rounded-tk px-3 py-2 text-xs text-muted hover:bg-bg hover:text-text max-[44rem]:self-center max-[44rem]:px-1.5 max-[44rem]:py-0"
    >
      {lines.map(({ key, text, short, bar }) => (
        <span key={key} className="grid gap-1.5">
          <span className="max-[44rem]:sr-only">{text}</span>
          {short && (
            <span aria-hidden="true" className="hidden tabular-nums max-[44rem]:inline">
              {short}
            </span>
          )}
          {bar !== undefined && (
            // The text says the same.
            <span aria-hidden="true" className="max-[44rem]:hidden">
              <ProgressBar value={bar} label={text} />
            </span>
          )}
        </span>
      ))}
    </Link>
  )
}
