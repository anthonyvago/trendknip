import { useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useGenerations, useVideoStyles, type Generation, type VideoStyle } from '../api/generate'
import { useSettings } from '../api/settings'
import { Button, ErrorNote, PageHeader } from '../components/ui'
import { StyleCard } from '../features/create/StyleCard'
import { DeleteStyle, EditStyle, NewStyle } from '../features/create/StyleDialogs'
import { nameOf } from '../features/create/styles'
import { VideoForm } from '../features/create/VideoForm'
import { VideoList } from '../features/create/VideoList'
import { useWishes } from '../features/create/wishes'
import { useReturnState } from '../features/settings/returnTo'
import { useI18n } from '../i18n'

type Open = { dialog: 'new' } | { dialog: 'edit' | 'delete'; id: string }

/** First a style, then a description, and then the user's own graphics card does the work. */
export function Create() {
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
      <PageHeader title={t('create.title')} intro={t('create.intro')} />
      {settings && !server && (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-tk border border-accent bg-surface p-4">
          <div className="min-w-60 flex-1">
            <h2 className="font-semibold">{t('create.connect.title')}</h2>
            <p className="text-sm text-muted">{t('create.connect.text')}</p>
          </div>
          <Link to="/settings/create" state={returnState} className="btn btn-primary">
            {t('create.connect.open')}
          </Link>
        </section>
      )}
      <ErrorNote error={styles.error ?? videos.error}>
        <Button onClick={() => void Promise.all([styles.refetch(), videos.refetch()])}>
          {t('projects.reload')}
        </Button>
      </ErrorNote>

      <Step number={1} title={t('create.style')}>
        <p className="-mt-2 max-w-prose text-xs text-muted">{t('create.style.drawn')}</p>
        <ul className="grid grid-cols-2 gap-4 max-[44rem]:grid-cols-1" aria-label={t('create.style')}>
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
              <h3 className="font-semibold">{t('create.new')}</h3>
              <p className="text-xs text-muted">{t('create.new.text')}</p>
            </div>
            <Button disabled={!server} onClick={() => setOpen({ dialog: 'new' })}>
              {t('create.new.open')}
            </Button>
          </li>
        </ul>
      </Step>

      <div ref={form}>
        <Step number={2} title={t('create.video')}>
          {chosen ? (
            <VideoForm style={chosen} server={server} wishes={wishes} onWishes={change} />
          ) : (
            <p className="text-sm text-muted">{t('create.video.first')}</p>
          )}
        </Step>
      </div>

      <section className="grid gap-4">
        <h2 className="font-display text-lg font-semibold">{t('create.list')}</h2>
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
