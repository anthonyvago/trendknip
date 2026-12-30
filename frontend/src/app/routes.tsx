import { Navigate, Route, Routes } from 'react-router-dom'

import { Discover } from '../pages/Discover'
import { StatusScreen } from '../pages/StatusScreen'
import { VideoDetail } from '../pages/VideoDetail'
import { Layout } from './Layout'

/** Each part of the app adds its screens here. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/discover" element={<Discover />} />
        <Route path="/discover/:videoId" element={<VideoDetail />} />
        <Route path="/projects" element={<StatusScreen />} />
        <Route path="/settings" element={<StatusScreen />} />
        <Route path="*" element={<Navigate to="/discover" replace />} />
      </Route>
    </Routes>
  )
}
