import type { ComponentType } from 'react'
import { Navigate, NavLink, useParams } from 'react-router-dom'

import { PageHeader } from '../components/ui'
import { StyleSettings } from '../features/customise/StyleSettings'
import { AiMethod } from '../features/settings/AiMethod'
import { SaveProvider } from '../features/settings/save'
import { About } from '../features/settings/sections/About'
import { Appearance } from '../features/settings/sections/Appearance'
import { Clips } from '../features/settings/sections/Clips'
import { Discover } from '../features/settings/sections/Discover'
import { Export } from '../features/settings/sections/Export'
import { Imports } from '../features/settings/sections/Imports'
import { Postiz } from '../features/settings/sections/Postiz'
import { Storage } from '../features/settings/sections/Storage'
import { Transcription } from '../features/settings/sections/Transcription'
import { UpdateSettings } from '../features/updates/UpdateSettings'
import { useI18n } from '../i18n'

const SECTIONS = {
  appearance: Appearance,
  storage: Storage,
  updates: UpdateSettings,
  about: About,
  discover: Discover,
  imports: Imports,
  ai: AiMethod,
  transcription: Transcription,
  clips: Clips,
  captions: StyleSettings,
  export: Export,
  postiz: Postiz,
} satisfies Record<string, ComponentType>
type SectionId = keyof typeof SECTIONS

const GROUPS = [
  { id: 'app', sections: ['appearance', 'storage', 'updates', 'about'] },
  { id: 'videos', sections: ['discover', 'imports'] },
  { id: 'making', sections: ['ai', 'transcription', 'clips', 'captions', 'export'] },
  { id: 'publishing', sections: ['postiz'] },
] as const satisfies { id: string; sections: SectionId[] }[]

/** Every section has its own address, so other screens can link to it: /settings/<section>. */
export function Settings() {
  const { t } = useI18n()
  const { section } = useParams()
  if (!section || !Object.hasOwn(SECTIONS, section)) {
    return <Navigate to="/settings/appearance" replace />
  }
  const id = section as SectionId
  const Section = SECTIONS[id]

  return (
    <SaveProvider>
      <div className="grid h-full grid-cols-[11.5rem_minmax(0,1fr)]">
        <nav
          aria-label={t('settings.nav')}
          className="grid content-start gap-4 overflow-y-auto border-r border-line px-3 py-6"
        >
          {GROUPS.map((group) => (
            <div key={group.id} className="grid gap-0.5">
              <p className="px-3 pb-1 text-xs text-muted">{t(`settings.group.${group.id}`)}</p>
              {group.sections.map((item) => (
                <NavLink key={item} to={`/settings/${item}`} className="nav-link [&.active]:bg-surface">
                  {t(`settings.section.${item}`)}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div key={id} className="overflow-y-auto">
          <div className="mx-auto grid max-w-2xl gap-8 px-8 py-8">
            <PageHeader title={t(`settings.section.${id}`)} intro={t(`settings.section.${id}.intro`)} />
            <div className="grid gap-8">
              <Section />
            </div>
          </div>
        </div>
      </div>
    </SaveProvider>
  )
}
