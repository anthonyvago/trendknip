import { Navigate, Route, Routes } from 'react-router-dom'

import { useSettings } from '../api/settings'
import { Onboarding } from '../pages/Onboarding'
import { Publish } from '../pages/Publish'
import { Settings } from '../pages/Settings'
import { Layout } from './Layout'

/** Each part of the app adds its screens here. */
export function AppRoutes() {
  const general = useSettings().data?.general
  if (!general?.terms_accepted_at || !general.onboarding_done) {
    return (
      <Routes>
        <Route path="/welcome/:step" element={<Onboarding />} />
        <Route path="*" element={<Navigate to="/welcome/start" replace />} />
      </Routes>
    )
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/publish" element={<Publish />} />
        <Route path="/settings/:section?" element={<Settings />} />
        <Route path="*" element={<Navigate to="/settings" replace />} />
      </Route>
    </Routes>
  )
}
