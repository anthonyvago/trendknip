import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { openExternal } from '../../api/bridge'
import type { FeedVideo, FeedView } from '../../api/discover'
import { formatDateTime, formatDuration, formatNumber } from '../../app/format'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { formatAge } from './format'
import { BookmarkIcon, ExternalIcon, MoreIcon } from './icons'
import { IconButton } from './IconButton'
import { Menu } from './Menu'
import { rememberOpened } from './session'
import { MAKE_CLIPS } from '../rights/newVideo'
import type { VideoActions } from './useVideoActions'

interface Props {
  video: FeedVideo
  view: FeedView
  actions: VideoActions
  /** Start watching whether the card is in view. Returns a function that stops it. */
  watch: (id: string, card: Element) => () => void
}

export function Thumbnail({ video, className = '' }: { video: FeedVideo; className?: string }) {
  const { t } = useI18n()
  const [failed, setFailed] = useState(false)
  return (
    <div className={`relative aspect-video overflow-hidden rounded-tk bg-surface ${className}`}>
      {!failed && (
        <img
          src={video.thumbnail_url}
          alt=""
          loading="lazy"
          decoding="async"
          className="size-full object-cover"
          onError={() => setFailed(true)}
        />
      )}
      <span className="absolute right-1.5 bottom-1.5 rounded-tk bg-bg/90 px-1.5 py-0.5 text-xs font-semibold tabular-nums">
        {video.live_state === 'none'
          ? formatDuration(video.duration_s)
          : t(`discover.${video.live_state}`)}
      </span>
    </div>
  )
}

/** Views and age, exactly as YouTube reports them. */
export function VideoFigures({ video }: { video: FeedVideo }) {
  const { t, language } = useI18n()
  return (
    <>
      {video.view_count !== null && (
        <>
          {t('discover.views', {
            count: video.view_count,
            views: formatNumber(video.view_count, language),
          })}
          {' · '}
        </>
      )}
      <time dateTime={video.published_at} title={formatDateTime(video.published_at, language)}>
        {formatAge(video.published_at, language)}
      </time>
    </>
  )
}

export function VideoCard({ video, view, actions, watch }: Props) {
  const { t } = useI18n()
  const card = useRef<HTMLElement>(null)
  const id = video.video_id
  const channelHidden = actions.isChannelHidden(video)
  const gone =
    view === 'hidden'
      ? video.mark !== 'hidden'
      : video.mark === 'hidden' || (view === 'default' && channelHidden)

  useEffect(
    () => (video.is_new && card.current ? watch(id, card.current) : undefined),
    [watch, id, video.is_new],
  )

  // Move the focus along when the user hides this card or brings it back.
  const acted = useRef(false)
  useEffect(() => {
    if (!acted.current) return
    acted.current = false
    card.current?.querySelector<HTMLElement>(gone ? '[data-undo]' : '[data-video]')?.focus()
  }, [gone])
  const act = (change: () => void) => () => {
    acted.current = true
    change()
  }

  const undo = act(() => {
    if (view === 'hidden') actions.hide(video)
    else if (video.mark === 'hidden') actions.showAgain(video)
    else actions.setChannelHidden(video, false)
  })
  const goneText =
    view === 'hidden'
      ? t('discover.restored')
      : video.mark === 'hidden'
        ? t('discover.hidden')
        : t('discover.channel_hidden', { channel: video.channel_title })

  const saved = video.mark === 'saved'
  return (
    <li className="relative">
      <article
        ref={card}
        aria-labelledby={`video-${id}`}
        className="relative flex h-full flex-col rounded-tk has-[[data-video]:focus-visible]:outline-2 has-[[data-video]:focus-visible]:outline-offset-4 has-[[data-video]:focus-visible]:outline-accent"
      >
        {/* Stays in place, invisible, so the other cards do not move. */}
        <div className={`flex grow flex-col ${gone ? 'invisible' : ''}`}>
          <Thumbnail video={video} />
          <h2 className="mt-2.5 line-clamp-2 leading-snug font-semibold break-words">
            <Link
              to={`/discover/${encodeURIComponent(id)}`}
              id={`video-${id}`}
              data-video={gone ? undefined : ''}
              title={video.title}
              className="outline-none! after:absolute after:inset-0"
              onClick={() => rememberOpened(id)}
            >
              {video.title}
            </Link>
          </h2>
          <p className="mt-1 truncate text-sm text-muted">
            {view === 'mine'
              ? video.clip_count
                ? t('discover.clips', { count: video.clip_count })
                : t('discover.clips.none')
              : video.channel_title}
          </p>
          <p className="truncate text-sm text-muted">
            {video.is_new && (
              <span className="mr-1.5 font-semibold text-accent">{t('discover.new')}</span>
            )}
            <VideoFigures video={video} />
          </p>
          {view === 'mine' && (
            <Link
              to={`/discover/${encodeURIComponent(id)}`}
              state={MAKE_CLIPS}
              aria-label={t('discover.make_clips_name', { title: video.title })}
              className="btn btn-secondary relative z-10 mt-2 self-start"
              onClick={() => rememberOpened(id)}
            >
              {t('discover.make_clips')}
            </Link>
          )}
          <div className="relative z-10 mt-auto flex items-center gap-2 pt-1 text-xs text-muted">
            <button
              type="button"
              aria-label={t('discover.watch_title', { title: video.title })}
              className="inline-flex cursor-pointer items-center gap-1 rounded-tk py-1 font-medium text-text hover:underline"
              onClick={() => void openExternal(video.url)}
            >
              YouTube
              <ExternalIcon />
            </button>
            <span className="truncate">{t(`discover.license.${video.license}`)}</span>
            <span className="ml-auto flex">
              <IconButton
                aria-label={t('discover.save_name', { title: video.title })}
                title={t('discover.save')}
                aria-pressed={saved}
                onClick={() => actions.setSaved(video, !saved)}
              >
                <BookmarkIcon filled={saved} />
              </IconButton>
              <Menu
                label={t('discover.more_name', { title: video.title })}
                hint={t('discover.more')}
                items={[
                  view === 'hidden'
                    ? {
                        label: t('discover.restore'),
                        onSelect: act(() => actions.showAgain(video)),
                      }
                    : {
                        label: t('discover.hide'),
                        onSelect: act(() => actions.hide(video)),
                      },
                  {
                    label: t(actions.isFollowed(video) ? 'discover.unfollow' : 'discover.follow'),
                    onSelect: () => actions.toggleFollow(video),
                  },
                  {
                    label: t(channelHidden ? 'discover.show_channel' : 'discover.hide_channel'),
                    onSelect: act(() => actions.setChannelHidden(video, !channelHidden)),
                  },
                ]}
              >
                <MoreIcon />
              </Menu>
            </span>
          </div>
        </div>
        {gone && (
          <div className="absolute inset-0 grid place-content-center justify-items-center gap-3 rounded-tk border border-dashed border-line p-4 text-center text-sm">
            <p className="line-clamp-3 text-muted">{goneText}</p>
            <Button data-undo onClick={undo}>
              {t('discover.undo')}
            </Button>
          </div>
        )}
      </article>
    </li>
  )
}
