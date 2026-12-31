import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { reveal } from '../../api/bridge'
import { isRendering, useExportClip, useExportTasks } from '../../api/clips'
import type { ApprovedClip } from '../../api/publish'
import { formatDuration } from '../../app/format'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReloadAfterExport } from '../editor/useEditor'
import { Thumbnail } from '../projects/Thumbnail'
import { usePublishErrorText } from './parts'

/** Save the clip as a file, or find the file that is already there. For the grid of a row. */
function ClipFile({ clip, sending }: { clip: ApprovedClip; sending: boolean }) {
  const { t } = useI18n()
  const errorText = usePublishErrorText()
  const start = useExportClip()
  const tasks = useExportTasks().data?.filter(({ clip_id }) => clip_id === clip.id)
  useReloadAfterExport(clip.job_id)
  const last = tasks?.at(-1)
  const busy = start.isPending || (last !== undefined && isRendering(last))
  const error = start.error ?? (last?.status === 'failed' ? last.error_code : null)
  // Newest first. After undoing a change, an older file can be the one that is right.
  const files = clip.exports.filter(({ exists }) => exists)
  const file = files.find(({ is_current }) => is_current) ?? files[0]
  const canExport = clip.source?.file_state === 'present'

  const show = file && (
    <Button
      variant="quiet"
      aria-label={t('publish.export.show.label', { title: clip.title })}
      onClick={() => void reveal(file.path)}
    >
      {t('publish.export.show')}
    </Button>
  )
  if (file?.is_current) return show

  const note = file ? 'publish.export.changed' : sending ? null : 'publish.export.none'
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        {show}
        {canExport ? (
          <Button
            aria-label={t('publish.export.action.label', { title: clip.title })}
            busy={busy}
            onClick={() => start.mutate(clip.id)}
          >
            {t(busy ? 'publish.export.busy' : 'publish.export.action')}
          </Button>
        ) : (
          <Link to={`/projects/${clip.job_id}`} className="btn btn-secondary">
            {t('rights.file.choose')}
          </Link>
        )}
      </div>
      <p role="status" className={`col-span-full text-xs ${error ? 'text-bad' : 'text-muted'}`}>
        {error ? (
          errorText(error)
        ) : (
          <>
            {note && t(note)}{' '}
            {canExport ? sending && t('publish.export.automatic') : t('publish.export.no_video')}
          </>
        )}
      </p>
    </>
  )
}

/** A clip with its file, and a checkbox when it can be chosen. */
export function ClipRow({
  clip,
  checked,
  onToggle,
  problem,
  sending = onToggle !== undefined,
  children,
}: {
  clip: ApprovedClip
  checked?: boolean
  onToggle?: () => void
  problem?: string
  /** Whether the clip is about to be published, and then exported by itself. */
  sending?: boolean
  /** What else can be done with the clip, below it. */
  children?: ReactNode
}) {
  const { t } = useI18n()
  const details = (
    <>
      <span className="grid h-12 w-20 shrink-0 place-items-center overflow-hidden rounded-tk bg-bg">
        <Thumbnail path={clip.thumbnail_url} />
      </span>
      <span className="min-w-0">
        <span className="line-clamp-2 text-sm font-medium break-words">{clip.title}</span>
        <span className="block truncate text-xs text-muted">
          {formatDuration(clip.duration_s)} · {t('publish.clips.from', { source: clip.source?.title ?? '' })}
        </span>
      </span>
    </>
  )
  return (
    <li className="grid grid-cols-1 gap-1 py-2.5">
      <div className="grid grid-cols-1 items-center justify-items-start gap-x-4 gap-y-2 min-[1100px]:grid-cols-[minmax(0,1fr)_auto]">
        {onToggle ? (
          <label className="flex w-full min-w-0 cursor-pointer items-center gap-3">
            <input
              type="checkbox"
              className="size-4 shrink-0 accent-accent"
              checked={checked}
              aria-invalid={problem !== undefined}
              onChange={onToggle}
            />
            {details}
          </label>
        ) : (
          <div className="flex w-full min-w-0 items-center gap-3">{details}</div>
        )}
        <ClipFile clip={clip} sending={sending} />
      </div>
      {problem && (
        <p className="text-xs text-bad">
          {problem}{' '}
          <Link to={`/projects/${clip.job_id}`} className="underline">
            {t('publish.clips.open')}
          </Link>
        </p>
      )}
      {children}
    </li>
  )
}
