import { useEffect, useRef, useState } from 'react'

import { formatDuration } from '../../../app/format'
import { Button } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Icon } from '../icons'
import { LONGEST_S, record, type Recorder } from './recorder'

/**
 * Records as long as it is on screen. Leaving, folding the section, or choosing another
 * clip turns the microphone off and forgets the sound.
 */
export function RecordingPanel({
  script,
  onStarted,
  onDone,
  onFailed,
  onCancel,
}: {
  script: string
  onStarted: () => void
  onDone: (sound: Blob) => void
  /** `reason` is an error code. */
  onFailed: (reason: unknown) => void
  onCancel: () => void
}) {
  const { t } = useI18n()
  const [recorder, setRecorder] = useState<Recorder | null>(null)
  const latest = useRef({ onStarted, onDone, onFailed })
  useEffect(() => {
    latest.current = { onStarted, onDone, onFailed }
  })

  useEffect(() => {
    const leaving = new AbortController()
    record(leaving.signal, (sound) => latest.current.onDone(sound)).then(
      (started) => {
        setRecorder(started)
        latest.current.onStarted()
      },
      (reason: unknown) => {
        if (!leaving.signal.aborted) latest.current.onFailed(reason)
      },
    )
    return () => leaving.abort()
  }, [])

  return (
    <div className="grid gap-3 rounded-tk border-2 border-bad p-3" data-recording="">
      {recorder ? (
        <Running recorder={recorder} />
      ) : (
        <p role="status" className="text-sm">
          {t('voice.asking')}
        </p>
      )}
      {script && (
        <p className="max-h-60 overflow-y-auto text-xl leading-8 font-semibold whitespace-pre-wrap">
          {script}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {recorder && (
          <Button autoFocus onClick={recorder.stop}>
            {t('voice.stop')}
          </Button>
        )}
        <Button variant="quiet" onClick={onCancel}>
          {t('voice.cancel')}
        </Button>
      </div>
    </div>
  )
}

/** The sign that the microphone is on, with the time and how loud it is. */
function Running({ recorder }: { recorder: Recorder }) {
  const { t } = useI18n()
  const [seconds, setSeconds] = useState(0)
  const bar = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const begin = performance.now()
    let request = 0
    const follow = () => {
      const elapsed = (performance.now() - begin) / 1000
      setSeconds(Math.floor(elapsed))
      if (bar.current) bar.current.style.width = `${Math.sqrt(recorder.level()) * 100}%`
      if (elapsed >= LONGEST_S) recorder.stop()
      else request = requestAnimationFrame(follow)
    }
    follow()
    return () => cancelAnimationFrame(request)
  }, [recorder])

  return (
    <>
      <div className="flex items-center gap-2 text-sm font-semibold text-bad">
        <Icon name="microphone" />
        <p role="status">{t('voice.recording')}</p>
        <span className="ml-auto tabular-nums">
          {formatDuration(seconds)} / {formatDuration(LONGEST_S)}
        </span>
      </div>
      <div
        role="img"
        aria-label={t('voice.level')}
        className="h-2 overflow-hidden rounded-full bg-surface"
      >
        <div ref={bar} className="h-full bg-accent" />
      </div>
    </>
  )
}
