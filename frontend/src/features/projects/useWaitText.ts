import { useJobs, type Job, type Stage } from '../../api/projects'
import { formatTime } from '../../app/format'
import { useI18n } from '../../i18n'

/** What a job waits for, in plain words. */
export function useWaitText() {
  const { t, language } = useI18n()
  return (stage: Stage | '' | undefined, { paused_until, source }: Job) => {
    if (stage === 'download' && paused_until) {
      const time = formatTime(paused_until, language)
      return t(source?.video_id ? 'projects.waiting.youtube' : 'projects.waiting.website', { time })
    }
    return stage ? t(`projects.waiting.${stage}`) : t('projects.queued')
  }
}

/** Its place among the videos that wait for the same, and which one is busy there. */
export function useLineText() {
  const { t, language } = useI18n()
  const jobs = useJobs().data
  return ({ status, place, waits_for, paused_until }: Job): string | null => {
    const busy = jobs?.find(({ id }) => id === waits_for)
    if (status !== 'queued' || paused_until || !place || !busy) return null
    const percent = busy.progress.toLocaleString(language, {
      style: 'percent',
      maximumFractionDigits: 0,
    })
    const line = place === 1 ? t('projects.line.next') : t('projects.line.place', { place })
    return `${line} ${t('projects.line.busy', { title: busy.source?.title ?? '', percent })}`
  }
}
