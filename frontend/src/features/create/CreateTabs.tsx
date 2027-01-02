import { NavLink } from 'react-router-dom'

import { useI18n } from '../../i18n'

const TABS = [
  { to: '/create', label: 'generate.tab.prompt' },
  { to: '/create/card', label: 'generate.tab.card' },
] as const

/** A finished video with a story and a voice, or loose footage of the user's own model. */
export function CreateTabs() {
  const { t } = useI18n()
  return (
    <nav aria-label={t('generate.tabs')} className="flex flex-wrap gap-1 border-b border-line">
      {TABS.map(({ to, label }) => (
        <NavLink
          key={to}
          to={to}
          end
          className="-mb-px border-b-2 border-transparent px-3 py-2 text-sm font-medium text-muted hover:text-text [&.active]:border-accent [&.active]:text-text"
        >
          {t(label)}
        </NavLink>
      ))}
    </nav>
  )
}
