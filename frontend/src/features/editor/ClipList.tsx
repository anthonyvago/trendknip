import { useEffect, useRef } from 'react'

import type { Clip, ClipStatus } from '../../api/clips'
import { formatDuration } from '../../app/format'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Choice } from './Choice'
import { FILTERS, LONG_LIST, type ClipFilter } from './clipFilter'
import { ratingOf } from './opening'
import { reasonText } from './reason'
import type { ClipSelection } from './useSelection'

const STATUS_COLOR: Record<ClipStatus, string> = {
  candidate: 'text-muted',
  kept: 'text-good',
  discarded: 'text-bad',
  exported: 'text-good',
}

export function ClipList({
  clips,
  total,
  filter,
  onFilter,
  selectedId,
  onSelect,
  selection,
  onDecide,
}: {
  /** What the filter leaves. */
  clips: Clip[]
  total: number
  filter: ClipFilter
  onFilter: (filter: ClipFilter) => void
  selectedId: string
  onSelect: (id: string) => void
  selection: ClipSelection
  onDecide: (status: 'kept' | 'discarded') => void
}) {
  const { t } = useI18n()
  const list = useRef<HTMLOListElement>(null)
  const focused = useRef<Element | null>(null)
  const quick = clips.some((clip) => clip.provider === 'quick')

  useEffect(() => {
    const item = list.current?.querySelector<HTMLElement>('[aria-current="true"]')
    item?.scrollIntoView({ block: 'nearest' })
    // Keep the keyboard on the clip when the arrow keys choose another one.
    // The clip before it can have left the list, for example when only new ones are shown.
    const isGone = focused.current?.isConnected === false && document.activeElement === document.body
    if (isGone || list.current?.contains(document.activeElement)) item?.focus()
  }, [selectedId])

  // The list is one stop for the Tab key. The arrow keys go through it.
  const stop = clips.some(({ id }) => id === selectedId) ? selectedId : clips[0]?.id

  return (
    <div className="grid min-h-44 flex-1 max-[44rem]:max-h-60 grid-rows-[auto_minmax(0,1fr)]">
      <header className="border-b border-line px-4 py-3">
        <h2 className="flex items-center justify-between gap-2 text-sm font-semibold">
          {t('projects.clips', { count: total })}
          {quick && (
            <span className="rounded-tk border border-line px-1.5 py-0.5 text-xs font-medium text-muted">
              {t('projects.method.quick')}
            </span>
          )}
        </h2>
        {/* Always there, so a screen reader hears how many clips are selected. */}
        <div className="flex flex-wrap justify-between gap-x-2 text-xs text-muted">
          <p role="status">
            {selection.ids.size > 0 && t('editor.selected', { count: selection.ids.size })}
          </p>
          {selection.ids.size > 0 && (
            <button
              type="button"
              className="cursor-pointer underline underline-offset-2 hover:text-text"
              onClick={selection.clear}
            >
              {t('editor.selected.clear')}
            </button>
          )}
        </div>
        {selection.ids.size > 0 && (
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            <Button
              className="px-2! py-1! text-xs!"
              aria-label={t('editor.selected.approve')}
              onClick={() => onDecide('kept')}
            >
              {t('editor.approve')}
            </Button>
            <Button
              className="px-2! py-1! text-xs!"
              aria-label={t('editor.selected.reject')}
              onClick={() => onDecide('discarded')}
            >
              {t('editor.reject')}
            </Button>
          </div>
        )}
        {total > LONG_LIST && (
          <div className="mt-2">
            <Choice
              label={t('editor.filter')}
              className="grid-flow-col grid-cols-[auto_1fr] grid-rows-2"
              options={FILTERS.map((value) => ({ value, label: t(`editor.filter.${value}`) }))}
              value={filter}
              onChange={onFilter}
            />
          </div>
        )}
        {quick && <p className="mt-1.5 text-xs text-muted">{t('editor.quick.help')}</p>}
      </header>
      <ol
        ref={list}
        className="overflow-y-auto p-2"
        aria-label={t('editor.clips')}
        onFocus={(event) => (focused.current = event.target)}
        onBlur={() => (focused.current = null)}
      >
        {!clips.length && (
          <li className="px-2 py-3 text-xs text-muted">{t('editor.filter.nothing')}</li>
        )}
        {clips.map((clip) => {
          const selected = clip.id === selectedId
          const rating = ratingOf(clip)
          const scored = !['own', 'made', 'generated'].includes(rating)
          const reason = reasonText(clip.reason, t)
          return (
            <li key={clip.id} className="relative">
              <input
                type="checkbox"
                // With the keyboard, S does this for the clip that is open.
                tabIndex={-1}
                aria-label={t('editor.select', { title: clip.title })}
                checked={selection.ids.has(clip.id)}
                onChange={({ nativeEvent }) => {
                  // The browser changes a checkbox with a click, also from the keyboard.
                  if (nativeEvent instanceof MouseEvent && nativeEvent.shiftKey) {
                    selection.extendTo(clip.id)
                  } else selection.toggle(clip.id)
                }}
                className="absolute top-9 left-2.5 size-4 cursor-pointer accent-accent"
              />
              <button
                type="button"
                aria-current={selected}
                tabIndex={clip.id === stop ? 0 : -1}
                onClick={(event) => {
                  if (event.shiftKey) selection.extendTo(clip.id)
                  else if (event.ctrlKey || event.metaKey) selection.add(clip.id)
                  else onSelect(clip.id)
                }}
                className={`grid w-full grid-cols-[1.75rem_minmax(0,1fr)] gap-x-2 rounded-tk border px-2 py-2.5 text-left text-sm outline-offset-[-2px] ${
                  selected
                    ? 'border-line bg-surface'
                    : `border-transparent hover:bg-surface ${clip.status === 'discarded' ? 'text-muted' : ''}`
                }`}
              >
                <span
                  className="font-display text-base leading-5 font-bold tabular-nums"
                  aria-label={
                    scored ? t('editor.score', { score: clip.score }) : undefined
                  }
                >
                  {scored ? clip.score : ''}
                </span>
                <span className="min-w-0">
                  <span className={`font-medium ${selected ? '' : 'line-clamp-2'}`}>
                    {clip.title}
                  </span>
                  <span className="mt-1 flex flex-wrap justify-between gap-x-2 text-xs text-muted">
                    <span className={`w-full ${rating === 'strong' ? 'font-medium text-text' : ''}`}>
                      {t(`editor.rating.${rating}`)}
                    </span>
                    <span className="tabular-nums">{formatDuration(clip.duration_s)}</span>
                    {clip.status === 'exported' && !clip.exports[0]?.is_current ? (
                      <span>{t('editor.status.changed')}</span>
                    ) : (
                      <span className={STATUS_COLOR[clip.status]}>
                        {t(`editor.status.${clip.status}`)}
                      </span>
                    )}
                  </span>
                  {selected && reason && (
                    <span className="mt-2 block border-t border-line pt-2 text-xs text-muted">
                      {reason}
                    </span>
                  )}
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </div>
  )
}
