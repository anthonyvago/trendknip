import { NavLink, Outlet } from 'react-router-dom'

import { UpdateBadge } from '../features/updates/AppUpdate'
import { useI18n, type MessageKey } from '../i18n'

const ITEMS: { to: string; label: MessageKey }[] = [
  { to: '/projects', label: 'nav.projects' },
  { to: '/settings', label: 'nav.settings' },
]

export function Layout() {
  const { t } = useI18n()
  return (
    <div className="grid h-screen grid-cols-[12rem_minmax(0,1fr)]">
      <nav aria-label={t('nav.label')} className="flex flex-col gap-1 border-r border-line bg-surface p-3">
        <p className="px-3 pt-2 pb-5 font-display text-lg font-bold">{t('app.name')}</p>
        {ITEMS.map(({ to, label }) => (
          <NavLink key={to} to={to} className={`nav-link ${to === '/settings' ? 'mt-auto' : ''}`}>
            {t(label)}
            {to === '/settings' && <UpdateBadge />}
          </NavLink>
        ))}
      </nav>
      <main className="min-w-0 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
