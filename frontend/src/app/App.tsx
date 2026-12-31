import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { HashRouter } from 'react-router-dom'

import { setBackgroundMode } from '../api/bridge'
import { useSettings } from '../api/settings'
import { CloseGuard } from '../features/close/CloseGuard'
import { CustomiseProvider } from '../features/customise/CustomiseProvider'
import { ThemeDraftBar } from '../features/customise/ThemeEditor'
import { AddVideosProvider } from '../features/projects/useAddVideos'
import { UpdateFrame } from '../features/updates/UpdateBar'
import { UpdatesProvider } from '../features/updates/UpdatesProvider'
import { detectLanguage, I18nProvider } from '../i18n'
import { StartScreen } from '../pages/StartScreen'
import { AppRoutes } from './routes'
import { trayLabels } from './trayLabels'
import { useBackend } from './useBackend'

function Main() {
  const settings = useSettings()
  const language = settings.data?.general.language ?? detectLanguage()
  const inBackground = settings.data?.general.run_in_background

  useEffect(() => {
    if (inBackground === undefined) return
    // Without a system tray, closing the window simply quits the app.
    setBackgroundMode(inBackground, trayLabels(language)).catch(() => undefined)
  }, [inBackground, language])

  if (!settings.data) return null
  return (
    <CustomiseProvider>
      <UpdatesProvider>
        <UpdateFrame>
          <HashRouter>
            <AddVideosProvider>
              <AppRoutes />
            </AddVideosProvider>
          </HashRouter>
        </UpdateFrame>
        <ThemeDraftBar />
      </UpdatesProvider>
    </CustomiseProvider>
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
      <CloseGuard />
      {!ready && (
        <div className={started ? 'fixed inset-0 z-50 bg-bg/90' : ''}>
          <StartScreen status={status} />
        </div>
      )}
    </I18nProvider>
  )
}
