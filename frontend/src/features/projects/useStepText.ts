import type { JobProgress } from '../../api/projects'
import { useI18n } from '../../i18n'
import { isThisComputer } from '../settings/validate'

/** From here on somebody starts to wonder whether it still works. */
const SLOW_S = 180

/** How long something still takes, in round numbers: it is an estimate. */
export function useTimeLeft() {
  const { t } = useI18n()
  return (seconds: number) => {
    const minutes = Math.round(seconds / 60)
    if (seconds < 45) return t('projects.left.soon')
    if (minutes < 60) {
      // From ten minutes on, a single minute says more than we know.
      const count = minutes < 10 ? Math.max(1, minutes) : Math.round(minutes / 5) * 5
      if (count < 60) return t('projects.left.minutes', { count })
    }
    const quarters = Math.round(seconds / 900)
    const count = Math.floor(quarters / 4)
    const rest = (quarters % 4) * 15
    return rest
      ? t('projects.left.hours_minutes', { count, minutes: rest })
      : t('projects.left.hours', { count })
  }
}

/** What a step is doing, in words: how far it is, how long it takes, and what an AI thinks about. */
export function useStepText() {
  const { t } = useI18n()
  const left = useTimeLeft()
  return ({ stage_progress, detail, seconds_left, thinking }: Partial<JobProgress>): string[] => {
    const lines: string[] = []
    if (stage_progress) {
      const percent = Math.floor(stage_progress * 100)
      lines.push(
        seconds_left == null
          ? t('projects.step.percent', { percent })
          : t('projects.step.percent_left', { percent, left: left(seconds_left) }),
      )
    }
    if (detail === 'model_download') lines.push(t('projects.stage.model'))
    if (thinking) {
      const { part, parts, seconds, model, server } = thinking
      const minutes = Math.floor(seconds / 60)
      const place = isThisComputer(server)
        ? t('settings.ollama.place.here')
        : new URL(server).hostname
      const busy = t(minutes ? 'projects.thinking.minutes' : 'projects.thinking', {
        model,
        place,
        count: minutes,
      })
      lines.push(parts > 1 ? `${t('projects.thinking.part', { part, parts })} ${busy}` : busy)
      if (seconds >= SLOW_S) lines.push(t('projects.thinking.slow'))
    }
    return lines
  }
}
