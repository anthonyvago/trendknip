import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { HashRouter } from 'react-router-dom'

import { useSettings } from '../api/settings'
import { CustomiseProvider } from '../features/customise/CustomiseProvider'
import { ThemeDraftBar } from '../features/customise/ThemeEditor'
import { UpdatesProvider } from '../features/updates/UpdatesProvider'
import { detectLanguage, I18nProvider } from '../i18n'
import { StartScreen } from '../pages/StartScreen'
import { AppRoutes } from './routes'
import { useBackend } from './useBackend'

function Main() {
  const settings = useSettings()
  if (!settings.data) return null
  return (
    <I18nProvider language={settings.data.general.language ?? detectLanguage()}>
      <CustomiseProvider>
        <UpdatesProvider>
          <HashRouter>
            <AppRoutes />
          </HashRouter>
          <ThemeDraftBar />
        </UpdatesProvider>
      </CustomiseProvider>
    </I18nProvider>
  )
}

export function App() {
  const status = useBackend()
  const queries = useQueryClient()
  const [started, setStarted] = useState(false)
  const ready = status.state === 'ready'

  useEffect(() => {
    if (!ready) return
    setStarted(true)
    // After a restart the backend has a new address, so ask everything again.
    void queries.invalidateQueries()
  }, [ready, queries])

  return (
    <>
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
    </>
  )
}
