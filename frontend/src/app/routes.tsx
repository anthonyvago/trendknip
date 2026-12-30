import { Navigate, Outlet, Route, Routes } from 'react-router-dom'

import { ErrorReport } from '../features/customise/ErrorReport'
import { StyleSettings } from '../features/customise/StyleSettings'
import { ThemeSettings } from '../features/customise/ThemeSettings'
import { UpdateSettings } from '../features/updates/UpdateSettings'
import { StatusScreen } from '../pages/StatusScreen'
import { Layout } from './Layout'

const Section = () => (
  <div className="mx-auto max-w-4xl p-8">
    <Outlet />
  </div>
)

/** Each part of the app adds its screens here. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/projects" element={<StatusScreen />} />
        <Route path="/settings" element={<StatusScreen />} />
        {/* Until the settings screen has a section for each. */}
        <Route path="/customise" element={<Section />}>
          <Route path="themes" element={<ThemeSettings />} />
          <Route path="styles" element={<StyleSettings />} />
          <Route path="updates" element={<UpdateSettings />} />
          <Route path="report" element={<ErrorReport />} />
        </Route>
        <Route path="*" element={<Navigate to="/projects" replace />} />
      </Route>
    </Routes>
  )
}
