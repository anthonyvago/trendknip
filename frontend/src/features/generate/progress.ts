import { useEffect, useState } from 'react'

import { isMaking, type Generation } from '../../api/generate'
import { formatDuration } from '../../app/format'
import { useI18n } from '../../i18n'

/** What is happening with a video or the examples of a style, in words. */
export function useProgressText(work: Generation | null, kind: 'video' | 'pictures') {
  const { t } = useI18n()
  const started = work?.status === 'running' && work.stage === 'working' ? work.started_at : null
  const seconds = useSecondsSince(started)
  if (!work || !isMaking(work)) return ''
  if (!work.stage) return t('generate.stage.queued')
  if (work.stage === 'working' && seconds !== null) {
    return t('generate.stage.working.time', { time: formatDuration(seconds) })
  }
  if (work.stage === 'fetching' && kind === 'pictures') return t('generate.stage.fetching.pictures')
  return t(`generate.stage.${work.stage}`)
}

function useSecondsSince(iso: string | null) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!iso) return
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [iso])
  return iso ? Math.max(0, (now - Date.parse(iso)) / 1000) : null
}
