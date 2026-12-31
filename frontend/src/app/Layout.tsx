import { useEffect, useRef } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'

import { useVersion } from '../api/system'
import { DropZone } from '../features/projects/DropZone'
import { FinishedBadge, FinishedNote, useFinishedWork } from '../features/projects/FinishedWork'
import { RunningWork } from '../features/projects/RunningWork'
import { useI18n, type MessageKey } from '../i18n'

const ITEMS: { to: string; label: MessageKey }[] = [
  { to: '/discover', label: 'nav.discover' },
  { to: '/create', label: 'nav.create' },
  { to: '/projects', label: 'nav.projects' },
  { to: '/publish', label: 'publish.nav' },
  { to: '/settings', label: 'nav.settings' },
]

/** The menu stands beside the screen, or above it in a narrow or zoomed window. */
export function Layout() {
  const { t } = useI18n()
  const { pathname } = useLocation()
  const work = useFinishedWork()
  const version = useVersion()
  const main = useRef<HTMLElement>(null)

  // The link that opened a screen may be gone. Continue in the new screen then,
  // unless that screen already chose where.
  const shown = useRef(pathname)
  useEffect(() => {
    if (shown.current === pathname) return
    shown.current = pathname
    if (document.activeElement === document.body) main.current?.focus({ preventScroll: true })
  }, [pathname])

  return (
    <DropZone>
      <div className="grid h-full grid-cols-[12rem_minmax(0,1fr)] max-[44rem]:grid-cols-1 max-[44rem]:grid-rows-[auto_minmax(0,1fr)]">
        <nav
          aria-label={t('nav.label')}
          className="flex flex-col gap-1 border-r border-line bg-surface p-3 max-[44rem]:flex-row max-[44rem]:flex-wrap max-[44rem]:gap-0 max-[44rem]:border-r-0 max-[44rem]:border-b max-[44rem]:p-1.5"
        >
          <p className="px-3 pt-2 pb-5 font-display text-lg font-bold max-[44rem]:hidden">
            {t('app.name')}
          </p>
          {ITEMS.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              className={`nav-link max-[44rem]:px-2 ${to === '/settings' ? 'mt-auto max-[44rem]:mt-0 max-[44rem]:ml-auto' : ''}`}
            >
              {t(label)}
              {to === '/projects' && <FinishedBadge work={work} />}
            </NavLink>
          ))}
          <RunningWork />
          {version && (
            <Link
              to="/settings/updates"
              className="link-quiet px-3! tabular-nums max-[44rem]:self-center max-[44rem]:px-1!"
            >
              <span className="max-[44rem]:sr-only">{t('nav.version')}</span> {version}
            </Link>
          )}
          <FinishedNote
            work={work}
            className="mt-2 max-[44rem]:fixed max-[44rem]:inset-x-3 max-[44rem]:bottom-3 max-[44rem]:z-10"
          />
        </nav>
        <main ref={main} tabIndex={-1} className="min-w-0 overflow-y-auto outline-none!">
          <Outlet />
        </main>
      </div>
    </DropZone>
  )
}
