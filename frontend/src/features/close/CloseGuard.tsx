import { useCallback, useEffect, useRef, useState } from 'react'

import { answerClose, onCloseRequested } from '../../api/bridge'
import { getHealth } from '../../api/system'
import { useWorkWatch } from '../../api/updates'
import { Button, Dialog } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { trayLabels } from '../../app/trayLabels'

/** Below the time the shell waits before it closes by itself (src-tauri/src/close.rs). */
const HEALTH_TIMEOUT_MS = 3000

/** What is running. Nothing when the backend does not answer: then closing must still work. */
async function runningWork(): Promise<string[]> {
  const stop = new AbortController()
  const timer = setTimeout(() => stop.abort(), HEALTH_TIMEOUT_MS)
  try {
    return (await getHealth(stop)).work
  } catch {
    return []
  } finally {
    clearTimeout(timer)
  }
}

/** Asks before the app closes while something is running (SPECIFICATION.md, 5.5). */
export function CloseGuard() {
  const { t, language } = useI18n()
  const [work, setWork] = useState<string[] | null>(null)
  const [inBackground, setInBackground] = useState(false)
  const [noTray, setNoTray] = useState(false)
  const labels = useRef(trayLabels(language))
  useEffect(() => {
    labels.current = trayLabels(language)
  }, [language])

  const answer = useCallback(
    (choice: Parameters<typeof answerClose>[0]) => answerClose(choice, labels.current),
    [],
  )

  useEffect(
    () =>
      onCloseRequested(() => {
        void runningWork().then((running) => {
          if (!running.length) return answer('close')
          setNoTray(false)
          setWork(running)
          return answer('asking')
        })
      }),
    [answer],
  )

  // The shell ignores this when the user opened the window again.
  useWorkWatch(inBackground, (working) => {
    if (working) return
    setInBackground(false)
    void answer('finished')
  })

  if (!work) return null
  const goOn = async () => {
    try {
      await answer('background')
      setInBackground(true)
      setWork(null)
    } catch {
      setNoTray(true)
    }
  }
  return (
    <Dialog
      title={t('close.title')}
      onClose={() => setWork(null)}
      footer={
        <>
          <Button onClick={() => setWork(null)}>{t('close.cancel')}</Button>
          <Button onClick={() => void answer('close')}>{t('close.anyway')}</Button>
          <Button variant="primary" data-autofocus onClick={() => void goOn()}>
            {t('close.background')}
          </Button>
        </>
      }
    >
      <p>{t('close.intro')}</p>
      <ul className="mt-2 list-disc pl-5">
        {work.map((kind) => {
          const key = `close.work.${kind}`
          return <li key={kind}>{t(hasMessage(key) ? key : 'close.work.other')}</li>
        })}
      </ul>
      <p className="mt-3 text-sm text-muted">{t('close.background.help')}</p>
      {noTray && (
        <p role="alert" className="mt-3 text-sm text-bad">
          {t('close.no_tray')}
        </p>
      )}
    </Dialog>
  )
}
