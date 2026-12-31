import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { StartScreen } from '../pages/StartScreen'
import { StatusScreen } from '../pages/StatusScreen'
import { useBackend } from './useBackend'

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
      {/* Stays in place when the backend restarts, so no work or message is lost. */}
      {started && (
        <div {...(!ready && { inert: '' })}>
          <StatusScreen />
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
