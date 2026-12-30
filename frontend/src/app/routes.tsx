import { Navigate, Route, Routes } from 'react-router-dom'

import { Project } from '../pages/Project'
import { Projects } from '../pages/Projects'
import { StatusScreen } from '../pages/StatusScreen'
import { Layout } from './Layout'

/** Each part of the app adds its screens here. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/projects" element={<Projects />} />
        <Route path="/projects/:jobId" element={<Project />} />
        <Route path="/settings" element={<StatusScreen />} />
        <Route path="*" element={<Navigate to="/projects" replace />} />
      </Route>
    </Routes>
  )
}
