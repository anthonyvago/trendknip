import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { useSettings } from '../api/settings'
import { ADD_VIDEO } from '../features/projects/useAddVideos'
import { Discover } from '../pages/Discover'
import { Onboarding } from '../pages/Onboarding'
import { Project } from '../pages/Project'
import { Projects } from '../pages/Projects'
import { Publish } from '../pages/Publish'
import { Settings } from '../pages/Settings'
import { VideoDetail } from '../pages/VideoDetail'
import { Layout } from './Layout'

/** Where the app opens. Without a key Discover has nothing to show yet. */
function Start() {
  const hasKey = useSettings().data?.keys_present.youtube_api_key
  // The first start can end with a video to add.
  const { state } = useLocation()
  if (state === ADD_VIDEO) return <Navigate to="/projects" state={state} replace />
  return <Navigate to={hasKey ? '/discover' : '/projects'} replace />
}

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
        <Route path="/publish" element={<Publish />} />
        <Route path="/settings/:section?" element={<Settings />} />
        <Route path="*" element={<Start />} />
      </Route>
    </Routes>
  )
}
