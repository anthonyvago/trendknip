import { useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useGenerations, useVideoStyles, type Generation, type VideoStyle } from '../api/generate'
import { useSettings } from '../api/settings'
import { Button, ErrorNote, PageHeader } from '../components/ui'
import { CreateTabs } from '../features/create/CreateTabs'
import { StyleCard } from '../features/generate/StyleCard'
import { DeleteStyle, EditStyle, NewStyle } from '../features/generate/StyleDialogs'
import { nameOf } from '../features/generate/styles'
import { VideoForm } from '../features/generate/VideoForm'
import { VideoList } from '../features/generate/VideoList'
import { useWishes } from '../features/generate/wishes'
import { useReturnState } from '../features/settings/returnTo'
import { useI18n } from '../i18n'

type Open = { dialog: 'new' } | { dialog: 'edit' | 'delete'; id: string }

/** First a style, then a description, and then the user's own graphics card does the work. */
export function Generate() {
  const { t } = useI18n()
  const settings = useSettings().data
  const styles = useVideoStyles()
  const videos = useGenerations()
  const returnState = useReturnState()
  const [wishes, change] = useWishes()
  const [open, setOpen] = useState<Open | null>(null)
  const form = useRef<HTMLDivElement>(null)

  const server = settings?.generate.comfyui_url || null
  const find = (id: string | null) => styles.data?.find((style) => style.id === id)
  const chosen = find(wishes.styleId)
  const subject = open && open.dialog !== 'new' ? find(open.id) : undefined
  const close = () => setOpen(null)

  const choose = (style: VideoStyle) => change({ styleId: style.id })
  const reuse = ({ style_id, prompt, ratio, seconds, quality }: Generation) => {
    change({ styleId: style_id, prompt, ratio, seconds, quality })
    form.current?.scrollIntoView({ block: 'center' })
    form.current?.querySelector('textarea')?.focus({ preventScroll: true })
  }

  return (
    <div className="mx-auto grid max-w-5xl gap-8 p-8 max-[44rem]:p-4">
      <CreateTabs />
      <PageHeader title={t('generate.title')} intro={t('generate.intro')} />
      {settings && !server && (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-tk border border-accent bg-surface p-4">
          <div className="min-w-60 flex-1">
            <h2 className="font-semibold">{t('generate.connect.title')}</h2>
            <p className="text-sm text-muted">{t('generate.connect.text')}</p>
          </div>
          <Link to="/settings/generate" state={returnState} className="btn btn-primary">
            {t('generate.connect.open')}
          </Link>
        </section>
      )}
      <ErrorNote error={styles.error ?? videos.error}>
        <Button onClick={() => void Promise.all([styles.refetch(), videos.refetch()])}>
          {t('projects.reload')}
        </Button>
      </ErrorNote>

      <Step number={1} title={t('generate.style')}>
        <p className="-mt-2 max-w-prose text-xs text-muted">{t('generate.style.drawn')}</p>
        <ul className="grid grid-cols-2 gap-4 max-[44rem]:grid-cols-1" aria-label={t('generate.style')}>
          {styles.data?.map((style) => (
            <StyleCard
              key={style.id}
              style={style}
              checked={style.id === chosen?.id}
              connected={server !== null}
              onChoose={() => choose(style)}
              onEdit={() => setOpen({ dialog: 'edit', id: style.id })}
              onDelete={() => setOpen({ dialog: 'delete', id: style.id })}
            />
          ))}
          <li className="grid content-center justify-items-start gap-3 rounded-tk border border-dashed border-line p-5">
            <div>
              <h3 className="font-semibold">{t('generate.new')}</h3>
              <p className="text-xs text-muted">{t('generate.new.text')}</p>
            </div>
            <Button disabled={!server} onClick={() => setOpen({ dialog: 'new' })}>
              {t('generate.new.open')}
            </Button>
          </li>
        </ul>
      </Step>

      <div ref={form}>
        <Step number={2} title={t('generate.video')}>
          {chosen ? (
            <VideoForm style={chosen} server={server} wishes={wishes} onWishes={change} />
          ) : (
            <p className="text-sm text-muted">{t('generate.video.first')}</p>
          )}
        </Step>
      </div>

      <section className="grid gap-4">
        <h2 className="font-display text-lg font-semibold">{t('generate.list')}</h2>
        {videos.data && (
          <VideoList
            videos={videos.data}
            styleName={(id) => {
              const style = find(id)
              return style ? nameOf(style, t) : null
            }}
            onReuse={reuse}
          />
        )}
      </section>

      {open?.dialog === 'new' && (
        <NewStyle
          onClose={close}
          onCreated={(style) => {
            choose(style)
            close()
          }}
        />
      )}
      {open?.dialog === 'edit' && subject && <EditStyle style={subject} onClose={close} />}
      {open?.dialog === 'delete' && subject && <DeleteStyle style={subject} onClose={close} />}
    </div>
  )
}

function Step({
  number,
  title,
  children,
}: {
  number: number
  title: string
  children: ReactNode
}) {
  return (
    <section className="grid gap-4">
      <h2 className="flex items-center gap-2.5 font-display text-lg font-semibold">
        <span
          aria-hidden="true"
          className="grid size-7 place-items-center rounded-full bg-accent text-sm font-bold text-on-accent"
        >
          {number}
        </span>
        {title}
      </h2>
      {children}
    </section>
  )
}
