import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import {
  useFeed,
  useFeedSources,
  useFeedStatus,
  useSync,
  type FeedVideo,
  type FeedView,
} from '../api/discover'
import { formatNumber } from '../app/format'
import { Button, EmptyState, ErrorNote } from '../components/ui'
import { Feed, FeedSkeleton } from '../features/discover/Feed'
import { KEY_SETTINGS, SyncProblem, syncProblem, SyncStatus } from '../features/discover/FeedStatus'
import { activeFilters, FilterBar, SourceChips } from '../features/discover/Filters'
import { ManageSources } from '../features/discover/ManageSources'
import { NoticeBar } from '../features/discover/NoticeBar'
import { Segmented } from '../features/discover/Segmented'
import { useFeedSession, useRememberedScroll, useShowChanges } from '../features/discover/session'
import { useVideoActions } from '../features/discover/useVideoActions'
import { LinkDialog } from '../features/links/LinkDialog'
import { useLinkDialog } from '../features/links/useLinkDialog'
import { ADD_VIDEO } from '../features/projects/useAddVideos'
import { useI18n } from '../i18n'

const VIEWS: FeedView[] = ['default', 'saved', 'hidden']

/** Tells what to do when there is nothing to show. */
function EmptyFeed({
  view,
  filtered,
  hasKey,
  onClear,
  onSync,
  onManage,
  onLink,
}: {
  view: FeedView
  filtered: boolean
  hasKey: boolean
  onClear: () => void
  onSync: () => void
  onManage: () => void
  onLink: () => void
}) {
  const { t } = useI18n()
  const navigate = useNavigate()
  if (view !== 'default' && !filtered) {
    return (
      <EmptyState
        title={t(`discover.empty.${view}`)}
        text={t(`discover.empty.${view}.text`)}
      />
    )
  }
  if (!hasKey) {
    return (
      <EmptyState title={t('discover.empty.key')} text={t('discover.empty.key.text')}>
        <Button variant="primary" onClick={() => navigate(KEY_SETTINGS)}>
          {t('discover.key_settings')}
        </Button>
        <Button onClick={() => navigate('/projects', { state: ADD_VIDEO })}>{t('discover.own_file')}</Button>
        <Button onClick={onLink}>{t('links.paste')}</Button>
      </EmptyState>
    )
  }
  if (filtered) {
    return (
      <EmptyState title={t('discover.empty.filtered')} text={t('discover.empty.filtered.text')}>
        <Button variant="primary" onClick={onClear}>
          {t('discover.filter.clear')}
        </Button>
      </EmptyState>
    )
  }
  return (
    <EmptyState title={t('discover.empty.feed')} text={t('discover.empty.feed.text')}>
      <Button variant="primary" onClick={onSync}>
        {t('discover.sync')}
      </Button>
      <Button onClick={onManage}>{t('discover.manage')}</Button>
    </EmptyState>
  )
}

export function Discover() {
  const { t, language } = useI18n()
  const screen = useRef<HTMLDivElement>(null)
  const { filters, asOf, setFilters, replaceFilters, showNew } = useFeedSession()
  const feed = useFeed(filters, asOf)
  const status = useFeedStatus(filters, asOf).data
  const sync = useSync()
  const actions = useVideoActions()
  const [managing, setManaging] = useState(false)
  const linkDialog = useLinkDialog()
  useRememberedScroll(screen)
  useShowChanges(status, showNew)

  const videos = useMemo(() => {
    const byId = new Map<string, FeedVideo>()
    // A video that moved between two pages must not show up twice.
    for (const page of feed.data?.pages ?? []) {
      for (const video of page.items) if (!byId.has(video.video_id)) byId.set(video.video_id, video)
    }
    return [...byId.values()]
  }, [feed.data])

  const total = feed.data?.pages[0]?.total ?? 0
  const newCount = filters.view === 'default' ? (status?.new_count ?? 0) : 0
  const problem = syncProblem(status, sync)
  const filtered = activeFilters(filters).length > 0

  // With nothing on screen there is no reading to disturb.
  const nothingShown = feed.isSuccess && !videos.length
  useEffect(() => {
    if (nothingShown && newCount > 0) showNew()
  }, [nothingShown, newCount, showNew])

  // The source was paused or deleted in the meantime.
  const sources = useFeedSources().data
  const sourceGone =
    filters.source !== undefined &&
    sources?.some(({ id, enabled }) => enabled && id === filters.source) === false
  useEffect(() => {
    if (sourceGone) setFilters({ source: undefined })
  })

  /** For buttons that disappear once pressed: the keyboard continues at the top of the screen. */
  const thenFocusScreen = (action: () => void) => () => {
    action()
    screen.current?.closest('main')?.focus({ preventScroll: true })
  }
  const openNew = thenFocusScreen(() => {
    showNew()
    const main = screen.current?.closest('main')
    if (main) main.scrollTop = 0
  })

  return (
    <div ref={screen} className="mx-auto flex max-w-[110rem] flex-col px-6 pt-6">
      <header className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <h1 className="font-display text-2xl font-bold">{t('nav.discover')}</h1>
        <Segmented
          label={t('discover.view')}
          value={filters.view}
          options={VIEWS.map((value) => ({ value, label: t(`discover.view.${value}`) }))}
          onChange={(view) => setFilters({ view })}
        />
        <div className="ml-auto flex items-center gap-3">
          <Button onClick={() => linkDialog.open()}>{t('links.paste')}</Button>
          <SyncStatus status={status} sync={sync} />
        </div>
      </header>

      <div className="mt-4 grid grid-cols-1 gap-3">
        {filters.view === 'default' && (
          <SourceChips
            selected={filters.source}
            onSelect={(source) => setFilters({ source })}
            onManage={() => setManaging(true)}
          />
        )}
        <FilterBar
          filters={filters}
          setFilters={setFilters}
          onClear={() => replaceFilters({ view: filters.view, source: filters.source })}
        />
      </div>

      {/* Floats over the list, so its arrival moves nothing. */}
      <div role="status" className="sticky top-3 z-20 h-0 text-center">
        {newCount > 0 && videos.length > 0 && (
          <Button variant="primary" className="translate-y-1.5 rounded-full shadow-lg" onClick={openNew}>
            {t('discover.new_videos', { count: newCount })}
          </Button>
        )}
      </div>
      <div className="my-3 flex min-h-6 items-center text-sm text-muted">
        {problem && status && videos.length > 0 ? (
          <SyncProblem code={problem} status={status} />
        ) : (
          videos.length > 0 && (
            <p>{t('discover.count', { count: total, total: formatNumber(total, language) })}</p>
          )
        )}
      </div>

      {feed.isPending ? (
        <FeedSkeleton />
      ) : feed.isError && !videos.length ? (
        <ErrorNote error={feed.error}>
          <Button onClick={thenFocusScreen(() => void feed.refetch())}>{t('discover.retry')}</Button>
        </ErrorNote>
      ) : videos.length ? (
        <Feed videos={videos} feed={feed} view={filters.view} actions={actions} />
      ) : status?.syncing ? (
        <FeedSkeleton />
      ) : newCount > 0 ? null : (
        <div className="grid gap-4">
          {problem && status?.has_key && (
            <div className="text-sm text-muted">
              <SyncProblem code={problem} status={status} />
            </div>
          )}
          <EmptyFeed
            view={filters.view}
            filtered={filtered}
            hasKey={status?.has_key ?? true}
            onClear={thenFocusScreen(() => replaceFilters({ view: filters.view }))}
            onSync={thenFocusScreen(() => sync.mutate())}
            onManage={() => setManaging(true)}
            onLink={() => linkDialog.open()}
          />
        </div>
      )}

      {linkDialog.link !== null && (
        <LinkDialog
          link={linkDialog.link}
          onLinkChange={linkDialog.open}
          onClose={linkDialog.close}
        />
      )}
      {managing && <ManageSources onClose={() => setManaging(false)} />}
      <NoticeBar notice={actions.notice} onClose={actions.dismissNotice} />
    </div>
  )
}
