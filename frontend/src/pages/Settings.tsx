import { useEffect, useRef, type ComponentType } from 'react'
import { Link, Navigate, NavLink, useParams } from 'react-router-dom'

import { PageHeader } from '../components/ui'
import { StyleSettings } from '../features/customise/StyleSettings'
import { AiMethod } from '../features/settings/AiMethod'
import { useReturnTo } from '../features/settings/returnTo'
import { SaveProvider } from '../features/settings/save'
import { About } from '../features/settings/sections/About'
import { Appearance } from '../features/settings/sections/Appearance'
import { Clips } from '../features/settings/sections/Clips'
import { Create } from '../features/settings/sections/Create'
import { Discover } from '../features/settings/sections/Discover'
import { Export } from '../features/settings/sections/Export'
import { Generate } from '../features/settings/sections/Generate'
import { Imports } from '../features/settings/sections/Imports'
import { Logo } from '../features/settings/sections/Logo'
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
  create: Create,
  generate: Generate,
  transcription: Transcription,
  clips: Clips,
  captions: StyleSettings,
  logo: Logo,
  export: Export,
  postiz: Postiz,
} satisfies Record<string, ComponentType>
type SectionId = keyof typeof SECTIONS

const GROUPS = [
  { id: 'app', sections: ['appearance', 'storage', 'updates', 'about'] },
  { id: 'videos', sections: ['discover', 'imports'] },
  { id: 'making', sections: ['ai', 'create', 'generate', 'transcription', 'clips', 'captions', 'logo', 'export'] },
  { id: 'publishing', sections: ['postiz'] },
] as const satisfies { id: string; sections: SectionId[] }[]

const returnText = (path: string) =>
  path.startsWith('/discover/')
    ? 'settings.return.video'
    : /^\/projects\/./.test(path)
      ? 'settings.return.project'
      : 'settings.return'

/** Every section has its own address, so other screens can link to it: /settings/<section>. */
export function Settings() {
  const { t } = useI18n()
  const { section } = useParams()
  const menu = useRef<HTMLElement>(null)
  const returnTo = useReturnTo()

  // In a narrow window the menu is a row that scrolls sideways.
  useEffect(() => {
    menu.current?.querySelector('.active')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }, [section])

  if (!section || !Object.hasOwn(SECTIONS, section)) {
    return <Navigate to="/settings/appearance" replace />
  }
  const id = section as SectionId
  const Section = SECTIONS[id]

  return (
    <SaveProvider>
      <div className="grid h-full grid-cols-[11.5rem_minmax(0,1fr)] max-[44rem]:grid-cols-1 max-[44rem]:grid-rows-[auto_minmax(0,1fr)]">
        <nav
          ref={menu}
          aria-label={t('settings.nav')}
          className="grid content-start gap-4 overflow-y-auto border-r border-line px-3 py-6 max-[44rem]:flex max-[44rem]:gap-3 max-[44rem]:overflow-x-auto max-[44rem]:border-r-0 max-[44rem]:border-b max-[44rem]:p-1.5"
        >
          {GROUPS.map((group) => (
            <div key={group.id} className="grid gap-0.5 max-[44rem]:flex">
              <p className="px-3 pb-1 text-xs text-muted max-[44rem]:hidden">{t(`settings.group.${group.id}`)}</p>
              {group.sections.map((item) => (
                <NavLink key={item} to={`/settings/${item}`} state={{ returnTo }} className="nav-link whitespace-nowrap [&.active]:bg-surface">
                  {t(`settings.section.${item}`)}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div key={id} className="overflow-y-auto">
          <div className="mx-auto grid max-w-2xl gap-8 px-8 py-8 max-[44rem]:px-5">
            {returnTo && (
              <Link
                to={returnTo}
                className="-mb-4 justify-self-start rounded-tk text-sm font-medium text-muted hover:text-text"
              >
                ← {t(returnText(returnTo))}
              </Link>
            )}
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
