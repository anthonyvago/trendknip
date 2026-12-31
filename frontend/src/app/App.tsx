import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { HashRouter } from 'react-router-dom'

import { setBackgroundMode } from '../api/bridge'
import { useSettings } from '../api/settings'
import { detectLanguage, I18nProvider, translate } from '../i18n'
import { StartScreen } from '../pages/StartScreen'
import { applyTheme, selectTheme } from '../themes/themes'
import { AppRoutes } from './routes'
import { useBackend } from './useBackend'

const lightScheme = matchMedia('(prefers-color-scheme: light)')

function Main() {
  const settings = useSettings()
  const appearance = settings.data?.appearance

  useEffect(() => {
    if (!appearance) return
    const apply = () => applyTheme(selectTheme(appearance, lightScheme.matches))
    apply()
    lightScheme.addEventListener('change', apply)
    return () => lightScheme.removeEventListener('change', apply)
  }, [appearance])

  const language = settings.data?.general.language ?? detectLanguage()
  const inBackground = settings.data?.general.run_in_background

  useEffect(() => {
    if (inBackground === undefined) return
    const labels = {
      open: translate(language, 'tray.open'),
      quit: translate(language, 'tray.quit'),
      failed: translate(language, 'tray.failed'),
    }
    // Without a system tray, closing the window simply quits the app.
    setBackgroundMode(inBackground, labels).catch(() => undefined)
  }, [inBackground, language])

  if (!settings.data) return null
  return (
    <HashRouter>
      <AppRoutes />
    </HashRouter>
  )
}

export function App() {
  const status = useBackend()
  const queries = useQueryClient()
  const [started, setStarted] = useState(false)
  const ready = status.state === 'ready'
  // Also for the start screen, which returns when the backend stops.
  const language = useSettings(started).data?.general.language ?? detectLanguage()

  useEffect(() => {
    if (!ready) return
    setStarted(true)
    // After a restart the backend has a new address, so ask everything again.
    void queries.invalidateQueries()
  }, [ready, queries])

  return (
    <I18nProvider language={language}>
      {/* Stays in place when the backend restarts, so no work or message is lost.
          React 18 does not know the `inert` attribute yet, hence the spread. */}
      {started && (
        <div {...(!ready && { inert: '' })}>
          <Main />
        </div>
      )}
      {!ready && (
        <div className={started ? 'fixed inset-0 z-50 bg-bg/90' : ''}>
          <StartScreen status={status} />
        </div>
      )}
    </I18nProvider>
  )
}
