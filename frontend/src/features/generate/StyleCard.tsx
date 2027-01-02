import { useState } from 'react'

import { mediaUrl } from '../../api/client'
import {
  isMaking,
  useCancelGeneration,
  useMakePictures,
  useRemovePictures,
  type VideoStyle,
} from '../../api/generate'
import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n, type MessageKey } from '../../i18n'
import { useProgressText } from './progress'
import { examplesOf, nameOf, noteOf } from './styles'

/** A style to choose, with its examples and what can be done with it. */
export function StyleCard({
  style,
  checked,
  connected,
  onChoose,
  onEdit,
  onDelete,
}: {
  style: VideoStyle
  checked: boolean
  /** ComfyUI is set up, so it can make examples. */
  connected: boolean
  onChoose: () => void
  onEdit: () => void
  onDelete: () => void
}) {
  const { t } = useI18n()
  const make = useMakePictures()
  const back = useRemovePictures()
  const cancel = useCancelGeneration()
  const progress = useProgressText(style.work, 'pictures')
  const name = nameOf(style, t)
  const note = noteOf(style, t)
  const busy = style.work !== null && isMaking(style.work)
  const stopped = style.work !== null && !busy
  const id = `style-${style.id}`

  const action = (key: MessageKey, onClick: () => void, pending = false) => (
    <Button
      variant="quiet"
      className="btn-small"
      busy={pending}
      aria-label={t('generate.style.label', { action: t(key), name })}
      onClick={onClick}
    >
      {t(key)}
    </Button>
  )

  return (
    <li
      className={`grid content-start rounded-tk border bg-surface ${checked ? 'border-accent ring-1 ring-accent' : 'border-line hover:border-muted'}`}
    >
      <label className="grid cursor-pointer gap-3 rounded-tk p-3 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent">
        <Examples style={style} name={name} />
        <span className="flex items-start gap-3">
          <input
            type="radio"
            name="video-style"
            className="mt-1 accent-accent"
            checked={checked}
            aria-labelledby={id}
            aria-describedby={`${id}-note`}
            onChange={onChoose}
          />
          <span className="min-w-0">
            <span id={id} className="block font-semibold break-words">
              {name}
            </span>
            <span id={`${id}-note`} className="line-clamp-2 text-xs text-muted">
              {note}
            </span>
          </span>
        </span>
      </label>
      <div className="grid gap-2 px-3 pb-2 text-xs">
        {style.written_by === 'failed' && <p className="text-muted">{t('generate.style.failed')}</p>}
        {busy && (
          <div role="status" className="grid gap-1.5">
            <p>{progress}</p>
            <ProgressBar value={null} label={progress} />
          </div>
        )}
        {stopped && <ErrorNote error={style.work?.error_code} />}
        <ErrorNote error={make.error ?? back.error ?? cancel.error} />
        <div className="flex flex-wrap gap-1">
          {busy
            ? action('generate.style.cancel', () => cancel.mutate(style.work!.id), cancel.isPending)
            : connected &&
              action(
                stopped
                  ? 'generate.style.again'
                  : style.pictures.length || !style.fixed
                    ? 'generate.style.own.again'
                    : 'generate.style.own.make',
                () => make.mutate(style.id),
                make.isPending,
              )}
          {style.fixed &&
            style.pictures.length > 0 &&
            action('generate.style.own.back', () => back.mutate(style.id), back.isPending)}
          {!style.fixed && style.look && action('generate.style.edit', onEdit)}
          {!style.fixed && !busy && action('generate.style.delete', onDelete)}
        </div>
      </div>
    </li>
  )
}

function Examples({ style, name }: { style: VideoStyle; name: string }) {
  const { t } = useI18n()
  const examples = examplesOf(style)
  const label = (index: number) => t('generate.style.example', { number: index + 1, name })
  if (!examples.length && !style.pictures.length) {
    const busy = style.work !== null && isMaking(style.work)
    return (
      <span className="grid aspect-[3/1] place-items-center rounded-tk border border-dashed border-line px-3 text-center text-xs text-muted">
        {t(busy ? 'generate.style.pending' : 'generate.style.none')}
      </span>
    )
  }
  return (
    <span className="grid grid-cols-3 gap-1.5">
      {examples.map((url, index) => (
        <img key={url} src={url} alt={label(index)} className={PICTURE} />
      ))}
      {style.pictures.map((url, index) => (
        // The signature in the address is new every time, the picture is not.
        <OwnPicture key={url.split('?')[0]} url={url} label={label(index)} />
      ))}
    </span>
  )
}

const PICTURE = 'aspect-square w-full rounded-tk bg-bg object-cover'

function OwnPicture({ url, label }: { url: string; label: string }) {
  const [first] = useState(url)
  return <img src={mediaUrl(first)} alt={label} className={PICTURE} />
}
