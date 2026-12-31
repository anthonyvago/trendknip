import { useEffect, useState } from 'react'

import { watchBackend, type BackendStatus } from '../api/bridge'
import { connect } from '../api/client'

export function useBackend(): BackendStatus {
  const [status, setStatus] = useState<BackendStatus>({ state: 'starting' })
  useEffect(
    () =>
      watchBackend((next) => {
        if (next.state === 'ready') connect(next.baseUrl, next.token)
        setStatus(next)
      }),
    [],
  )
  return status
}
