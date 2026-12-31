import { useEffect, useRef, type KeyboardEvent } from 'react'

import type { FeedVideo, FeedView, useFeed } from '../../api/discover'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnToCard } from './session'
import { useSeen } from './useSeen'
import type { VideoActions } from './useVideoActions'
import { VideoCard } from './VideoCard'

const GRID = 'grid grid-cols-[repeat(auto-fill,minmax(min(17rem,100%),1fr))] gap-x-5 gap-y-8'
/** Start loading well before the end is in view. */
const LOAD_AHEAD = '800px'

/** Same shape as real cards, so nothing moves when they arrive. */
export function FeedSkeleton() {
  const { t } = useI18n()
  return (
    <div role="status" aria-label={t('discover.loading')} className={GRID}>
      {Array.from({ length: 9 }, (_, index) => (
        <div key={index} className="grid animate-pulse gap-2.5">
          <div className="aspect-video rounded-tk bg-surface" />
          <div className="h-4 w-4/5 rounded-tk bg-surface" />
          <div className="h-3 w-1/2 rounded-tk bg-surface" />
          <div className="h-12" />
        </div>
      ))}
    </div>
  )
}

/** Arrow keys walk through the grid the way it looks. */
function moveFocus(event: KeyboardEvent<HTMLUListElement>) {
  const links = [
    ...event.currentTarget.querySelectorAll<HTMLElement>('[data-video], [data-undo]'),
  ]
  const current = links.indexOf(event.target as HTMLElement)
  if (current < 0) return
  const top = (link: HTMLElement | undefined) => link?.closest('li')?.offsetTop
  const firstRow = links.findIndex((link) => top(link) !== top(links[0]))
  const columns = firstRow < 0 ? links.length : firstRow
  const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns }[event.key]
  const next = step === undefined ? undefined : links[current + step]
  if (!next) return
  event.preventDefault()
  next.focus()
  next.closest('li')?.scrollIntoView({ block: 'nearest' })
}

export function Feed({
  videos,
  feed,
  view,
  actions,
}: {
  videos: FeedVideo[]
  feed: ReturnType<typeof useFeed>
  view: FeedView
  actions: VideoActions
}) {
  const { t } = useI18n()
  const watch = useSeen()
  useReturnToCard()
  const list = useRef<HTMLUListElement>(null)
  const end = useRef<HTMLDivElement>(null)
  const { hasNextPage, isFetching, isFetchNextPageError, fetchNextPage } = feed

  useEffect(() => {
    // After an error the user decides when to try again.
    if (!end.current || !hasNextPage || isFetching || isFetchNextPageError) return
    const observer = new IntersectionObserver(
      ([entry]) => entry?.isIntersecting && void fetchNextPage(),
      { root: end.current.closest('main'), rootMargin: LOAD_AHEAD },
    )
    observer.observe(end.current)
    return () => observer.disconnect()
  }, [hasNextPage, isFetching, isFetchNextPageError, fetchNextPage])

  const loadMore = async () => {
    const shown = videos.length
    await fetchNextPage()
    // The button keeps its place below the new cards, so go to the first of those.
    requestAnimationFrame(() =>
      list.current?.children[shown]?.querySelector<HTMLElement>('[data-video]')?.focus(),
    )
  }

  return (
    <>
      <ul
        ref={list}
        aria-label={t('discover.list')}
        className={`${GRID} transition-opacity ${feed.isPlaceholderData ? 'opacity-50' : ''}`}
        onKeyDown={moveFocus}
      >
        {videos.map((video) => (
          <VideoCard
            key={video.video_id}
            video={video}
            view={view}
            actions={actions}
            watch={watch}
          />
        ))}
      </ul>
      <div ref={end} className="grid min-h-16 place-items-center py-6">
        {isFetchNextPageError && <ErrorNote error={feed.error} />}
        {hasNextPage && (
          <Button busy={isFetching} onClick={() => void loadMore()}>
            {t(isFetching ? 'discover.loading_more' : 'discover.load_more')}
          </Button>
        )}
      </div>
    </>
  )
}
