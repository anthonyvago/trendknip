import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useJobs, type Job } from '../../api/projects'
import { formatDateTime } from '../../app/format'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { FindAgain } from './FindAgain'

const SERVICES: Record<string, string> = {
  anthropic: 'Anthropic',
  openai: 'OpenAI',
  gemini: 'Gemini',
  ollama: 'Ollama',
}

/** Every analysis of the same video, and the way to make another one. */
export function Analyses({ job, className = '' }: { job: Job; className?: string }) {
  const { t, language } = useI18n()
  const [again, setAgain] = useState(false)
  const all = useJobs().data?.filter(({ source_id }) => source_id === job.source_id) ?? []

  const method = (provider: string) =>
    provider === 'quick'
      ? t('projects.method.quick')
      : t('projects.analyses.ai', { name: SERVICES[provider] ?? provider })
  const state = ({ status, clip_count }: Job) =>
    status === 'done' ? t('projects.clips', { count: clip_count }) : t(`projects.state.${status}`)

  // A video from a prompt has no highlights to look for.
  if (job.source?.type === 'made') return null
  if (all.length < 2 && job.status !== 'done') return null
  return (
    <section aria-label={t('projects.analyses')} className={`grid gap-2 text-xs ${className}`}>
      {all.length > 1 && (
        <>
          <h2 className="font-medium">{t('projects.analyses')}</h2>
          <ul className="grid gap-0.5">
            {all.map((other) => (
              <li key={other.id}>
                <Link
                  to={`/projects/${other.id}`}
                  aria-current={other.id === job.id ? 'page' : undefined}
                  className="block rounded-tk px-2 py-1 text-muted hover:text-text aria-[current=page]:bg-surface aria-[current=page]:text-text"
                >
                  {method(other.provider)}, {state(other)}
                  <span className="block">{formatDateTime(other.created_at, language)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
      {job.status === 'done' && job.source && (
        <Button className="btn-small justify-self-start" onClick={() => setAgain(true)}>
          {t('projects.again')}
        </Button>
      )}
      {again && job.source && <FindAgain source={job.source} onClose={() => setAgain(false)} />}
    </section>
  )
}
