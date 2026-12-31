import type { Job, Stage } from '../../api/projects'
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
