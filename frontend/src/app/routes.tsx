import { Navigate, Route, Routes } from 'react-router-dom'

import { Publish } from '../pages/Publish'
import { StatusScreen } from '../pages/StatusScreen'
import { Layout } from './Layout'

/** Each part of the app adds its screens here. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/projects" element={<StatusScreen />} />
        <Route path="/publish" element={<Publish />} />
        <Route path="/settings" element={<StatusScreen />} />
        <Route path="*" element={<Navigate to="/projects" replace />} />
      </Route>
    </Routes>
  )
}
