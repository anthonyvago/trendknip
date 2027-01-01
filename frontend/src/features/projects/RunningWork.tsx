import { Link } from 'react-router-dom'

import { useCreations } from '../../api/create'
import { isActive, useJobs } from '../../api/projects'
import { useSets } from '../../api/voices'
import { ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { runningCreations } from '../create/progress'
import { useAddVideos } from './useAddVideos'

/** What the app is doing with videos, in the menu of every screen. Each line leads to where it happens. */
export function RunningWork() {
  const { t, language } = useI18n()
  const { adding, arrived } = useAddVideos()
  const creating = runningCreations(useCreations().data ?? [])
  const jobs = useJobs().data ?? []
  const active = jobs.filter(isActive)
  const framing = jobs.reduce((sum, { framing: f }) => sum + (f ? f.total - f.done : 0), 0)
  const progress = active.reduce((sum, job) => sum + job.progress, 0) / (active.length || 1)
  const inPercent = (value: number) =>
    value.toLocaleString(language, { style: 'percent', maximumFractionDigits: 0 })
  const percent = inPercent(progress)

  const coming = useSets().data?.sets.filter(({ state }) => state !== 'away' && state !== 'no_space') ?? []
  const bytes = coming.reduce((sum, set) => sum + set.size_bytes, 0)
  const voices = coming.reduce((sum, set) => sum + set.size_bytes * set.progress, 0) / (bytes || 1)
  const fetching = coming.some(({ state }) => state === 'coming' || state === 'queued')

  const lines = [
    creating && {
      key: 'creating',
      to: '/create',
      text: t('create.work', { count: creating.count, percent: inPercent(creating.progress) }),
      short: inPercent(creating.progress),
      bar: creating.progress,
    },
    adding && {
      key: 'adding',
      to: '/projects',
      text: t('projects.work.adding', { number: adding.number, total: adding.total }),
      short: `${adding.number}/${adding.total}`,
      bar: adding.progress,
    },
    !adding &&
      arrived && {
        key: 'arrived',
      to: '/projects',
        text: t('projects.work.arrived', { count: arrived.length }),
        short: null,
        bar: undefined,
      },
    active.length > 0 && {
      key: 'busy',
      to: '/projects',
      text: t('projects.work.busy', { count: active.length, percent }),
      short: percent,
      bar: progress,
    },
    framing > 0 && {
      key: 'framing',
      to: '/projects',
      text: t('projects.work.framing', { count: framing }),
      short: null,
      bar: undefined,
    },
    fetching && {
      key: 'voices',
      to: '/settings/create',
      text: t('voices.work', { percent: inPercent(voices) }),
      short: inPercent(voices),
      bar: voices,
    },
  ].filter((line) => line !== null && line !== false)

  if (!lines.length) return null
  return (
    <div className="grid max-[44rem]:flex max-[44rem]:self-center">
      {lines.map(({ key, to, text, short, bar }) => (
        <Link
          key={key}
          to={to}
          className="grid gap-1.5 rounded-tk px-3 py-1.5 text-xs text-muted hover:bg-bg hover:text-text max-[44rem]:px-1.5 max-[44rem]:py-0"
        >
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
        </Link>
      ))}
    </div>
  )
}
