import { Navigate, Route, Routes } from 'react-router-dom'

import { useSettings } from '../api/settings'
import { Create } from '../pages/Create'
import { Discover } from '../pages/Discover'
import { Onboarding } from '../pages/Onboarding'
import { Project } from '../pages/Project'
import { Projects } from '../pages/Projects'
import { Publish } from '../pages/Publish'
import { Settings } from '../pages/Settings'
import { VideoDetail } from '../pages/VideoDetail'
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
        <Route path="/discover" element={<Discover />} />
        <Route path="/discover/:videoId" element={<VideoDetail />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/projects/:jobId" element={<Project />} />
        <Route path="/create" element={<Create />} />
        <Route path="/publish" element={<Publish />} />
        <Route path="/settings/:section?" element={<Settings />} />
        <Route path="*" element={<Navigate to="/discover" replace />} />
      </Route>
    </Routes>
  )
}
