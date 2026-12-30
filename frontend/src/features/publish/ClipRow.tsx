import { Link } from 'react-router-dom'

import { reveal } from '../../api/bridge'
import { mediaUrl } from '../../api/client'
import { isRendering, useExportClip, useExportTasks } from '../../api/clips'
import type { ApprovedClip } from '../../api/publish'
import { formatDuration } from '../../app/format'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReloadAfterExport } from '../editor/useEditor'
import { usePublishErrorText } from './parts'

/** Save the clip as a file, or find the file that is already there. */
function ClipFile({ clip, note }: { clip: ApprovedClip; note: string }) {
  const { t } = useI18n()
  const errorText = usePublishErrorText()
  const start = useExportClip()
  const tasks = useExportTasks().data?.filter(({ clip_id }) => clip_id === clip.id)
  useReloadAfterExport(clip.job_id)
  const last = tasks?.at(-1)
  const busy = start.isPending || (last !== undefined && isRendering(last))
  const error = start.error ?? (last?.status === 'failed' ? last.error_code : null)
  const file = clip.exports.find(({ exists }) => exists)

  if (file)
    return (
      <Button
        variant="quiet"
        aria-label={t('publish.export.show.label', { title: clip.title })}
        onClick={() => void reveal(file.path)}
      >
        {t('publish.export.show')}
      </Button>
    )
  return (
    <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
      <span role="status" className={`text-xs ${error ? 'text-bad' : 'text-muted'}`}>
        {error ? errorText(error) : note}
      </span>
      <Button
        aria-label={t('publish.export.action.label', { title: clip.title })}
        busy={busy}
        onClick={() => start.mutate(clip.id)}
      >
        {t(busy ? 'publish.export.busy' : 'publish.export.action')}
      </Button>
    </div>
  )
}

/** A clip with its file, and a checkbox when it can be chosen. */
export function ClipRow({
  clip,
  checked,
  onToggle,
  problem,
}: {
  clip: ApprovedClip
  checked?: boolean
  onToggle?: () => void
  problem?: string
}) {
  const { t } = useI18n()
  const details = (
    <>
      <span className="grid h-12 w-20 shrink-0 place-items-center overflow-hidden rounded-tk bg-bg">
        {clip.thumbnail_url && (
          <img src={mediaUrl(clip.thumbnail_url)} alt="" className="size-full object-cover" />
        )}
      </span>
      <span className="min-w-0">
        <span className="line-clamp-2 text-sm font-medium">{clip.title}</span>
        <span className="block truncate text-xs text-muted">
          {formatDuration(clip.duration_s)} · {t('publish.clips.from', { source: clip.source?.title ?? '' })}
        </span>
      </span>
    </>
  )
  return (
    <li className="grid gap-1 py-2.5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {onToggle ? (
          <label className="flex min-w-60 flex-1 cursor-pointer items-center gap-3">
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
          <div className="flex min-w-60 flex-1 items-center gap-3">{details}</div>
        )}
        <div className="ml-auto">
          <ClipFile
            clip={clip}
            note={t(onToggle ? 'publish.export.automatic' : 'publish.export.none')}
          />
        </div>
      </div>
      {problem && (
        <p className="text-xs text-bad">
          {problem}{' '}
          <Link to={`/projects/${clip.job_id}`} className="underline">
            {t('publish.clips.open')}
          </Link>
        </p>
      )}
    </li>
  )
}
