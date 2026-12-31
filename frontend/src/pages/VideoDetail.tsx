import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'

import { openExternal } from '../api/bridge'
import { ApiError, mediaUrl } from '../api/client'
import { useVideo, type VideoDetails } from '../api/discover'
import { formatDateTime, formatDuration } from '../app/format'
import { Button, EmptyState, ErrorNote } from '../components/ui'
import { BackIcon, BookmarkIcon, ExternalIcon } from '../features/discover/icons'
import { NoticeBar } from '../features/discover/NoticeBar'
import { languageName } from '../features/discover/places'
import { useVideoActions } from '../features/discover/useVideoActions'
import { AnalyseVideo } from '../features/rights/AnalyseVideo'
import { useI18n } from '../i18n'

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-0.5 text-sm break-words">{children}</dd>
    </div>
  )
}

function Facts({ video }: { video: VideoDetails }) {
  const { t, language } = useI18n()
  return (
    <section aria-label={t('discover.about')} className="border-t border-line pt-5">
      <dl className="grid grid-cols-[repeat(auto-fill,minmax(9rem,1fr))] gap-x-6 gap-y-4">
        {video.view_count !== null && (
          <Fact label={t('discover.about.views')}>{video.view_count.toLocaleString(language)}</Fact>
        )}
        <Fact label={t('discover.about.published')}>
          {formatDateTime(video.published_at, language)}
        </Fact>
        <Fact label={t('discover.about.duration')}>
          {video.live_state === 'none'
            ? formatDuration(video.duration_s)
            : t(`discover.${video.live_state}`)}
        </Fact>
        {video.language && (
          <Fact label={t('discover.about.language')}>{languageName(video.language, language)}</Fact>
        )}
        <Fact label={t('discover.about.license')}>
          {t(
            video.license === 'creativeCommon'
              ? 'discover.license.creativeCommon'
              : 'discover.about.license.youtube',
          )}
        </Fact>
        <Fact label={t('discover.about.source')}>{t('discover.about.source.text')}</Fact>
      </dl>
    </section>
  )
}

function Details({ video }: { video: VideoDetails }) {
  const { t } = useI18n()
  const actions = useVideoActions()
  const saved = video.mark === 'saved'
  return (
    <>
      <div className="grid content-start gap-5">
        {/* The official player: nothing may cover it, and it keeps its own controls. */}
        <iframe
          src={mediaUrl(video.embed_url)}
          title={t('discover.player', { title: video.title })}
          allow="fullscreen; encrypted-media; picture-in-picture"
          allowFullScreen
          referrerPolicy="strict-origin-when-cross-origin"
          className="aspect-video w-full rounded-tk bg-surface"
        />
        <header>
          <h1 className="font-display text-xl leading-snug font-bold break-words">{video.title}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-muted">
            {video.channel_title}
            <button
              type="button"
              className="cursor-pointer rounded-tk font-medium text-text underline-offset-4 hover:underline"
              onClick={() => actions.toggleFollow(video)}
            >
              {t(actions.isFollowed(video) ? 'discover.unfollow' : 'discover.follow')}
            </button>
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button onClick={() => void openExternal(video.url)}>
              <ExternalIcon />
              {t('discover.watch')}
            </Button>
            <Button
              aria-pressed={saved}
              onClick={() => actions.setSaved(video, !saved)}
            >
              <BookmarkIcon filled={saved} />
              {t(saved ? 'discover.saved' : 'discover.save')}
            </Button>
          </div>
        </header>
        <Facts video={video} />
      </div>
      <AnalyseVideo video={video} />
      <NoticeBar notice={actions.notice} onClose={actions.dismissNotice} />
    </>
  )
}

export function VideoDetail() {
  const { t } = useI18n()
  const { videoId = '' } = useParams()
  const video = useVideo(videoId)
  const screen = useRef<HTMLDivElement>(null)
  const missing = video.error instanceof ApiError && video.error.status === 404

  useLayoutEffect(() => {
    const main = screen.current?.closest('main')
    if (main) main.scrollTop = 0
  }, [videoId])

  return (
    <div ref={screen} className="mx-auto max-w-6xl px-6 py-5">
      <Link
        to="/discover"
        className="mb-4 inline-flex items-center gap-2 rounded-tk text-sm font-medium text-muted hover:text-text"
      >
        <BackIcon />
        {t('discover.back')}
      </Link>
      {missing ? (
        <EmptyState title={t('discover.gone')} text={t('discover.gone.text')} />
      ) : video.data ? (
        <div className="grid grid-cols-[minmax(0,1fr)_19rem] items-start gap-6 max-[44rem]:grid-cols-1 xl:grid-cols-[minmax(0,1fr)_21rem]">
          <Details key={videoId} video={video.data} />
        </div>
      ) : video.isError ? (
        <ErrorNote error={video.error}>
          <Button onClick={() => void video.refetch()}>{t('discover.retry')}</Button>
        </ErrorNote>
      ) : (
        <div className="aspect-video animate-pulse rounded-tk bg-surface" />
      )}
    </div>
  )
}
