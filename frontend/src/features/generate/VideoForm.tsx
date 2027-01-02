import type { FormEvent, ReactNode } from 'react'

import { useCreateVideo, type Quality, type VideoStyle } from '../../api/generate'
import type { Ratio } from '../../api/settings'
import { Button, ErrorNote, Field } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Segmented } from '../discover/Segmented'
import { TextArea } from '../publish/parts'
import { nameOf } from './styles'
import type { Wishes } from './wishes'

const RATIOS: Ratio[] = ['9:16', '1:1', '16:9']
const SECONDS = [2, 3, 4, 5]
const QUALITIES: Quality[] = ['draft', 'full']

/** The second step: what there is to see, in the style of the first step. */
export function VideoForm({
  style,
  server,
  wishes,
  onWishes,
}: {
  style: VideoStyle
  /** Null while ComfyUI is not set up. */
  server: string | null
  wishes: Wishes
  onWishes: (change: Partial<Wishes>) => void
}) {
  const { t } = useI18n()
  const create = useCreateVideo()
  const { prompt, ratio, seconds, quality } = wishes
  const ready = Boolean(server && prompt.trim() && style.look)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!ready || create.isPending) return
    create.mutate({ style_id: style.id, prompt: prompt.trim(), ratio, seconds, quality })
  }

  return (
    <form onSubmit={submit} className="grid gap-5 rounded-tk border border-line bg-surface p-5">
      <p className="text-sm font-medium">{t('generate.video.style', { name: nameOf(style, t) })}</p>
      <Field label={t('generate.video.prompt')} help={t('generate.video.prompt.help')}>
        {(props) => (
          <TextArea
            {...props}
            rows={4}
            maxLength={2000}
            placeholder={t('generate.video.prompt.example')}
            value={prompt}
            onChange={({ target }) => onWishes({ prompt: target.value })}
          />
        )}
      </Field>
      <div className="flex flex-wrap gap-x-8 gap-y-4">
        <Option label={t('generate.video.ratio')}>
          <Segmented
            label={t('generate.video.ratio')}
            value={ratio}
            onChange={(next) => onWishes({ ratio: next })}
            options={RATIOS.map((value) => ({ value, label: value }))}
          />
        </Option>
        <Option label={t('generate.video.seconds')}>
          <Segmented
            label={t('generate.video.seconds')}
            value={String(seconds)}
            onChange={(next) => onWishes({ seconds: Number(next) })}
            options={SECONDS.map((count) => ({
              value: String(count),
              label: t('generate.video.seconds.value', { count }),
            }))}
          />
        </Option>
        <Option
          label={t('generate.video.quality')}
          help={t(`generate.video.quality.${quality}.help`)}
        >
          <Segmented
            label={t('generate.video.quality')}
            value={quality}
            onChange={(next) => onWishes({ quality: next })}
            options={QUALITIES.map((value) => ({
              value,
              label: t(`generate.video.quality.${value}`),
            }))}
          />
        </Option>
      </div>
      <div className="grid gap-1 text-xs text-muted">
        <p>{t('generate.video.silent')}</p>
        {server && <p>{t('generate.video.server', { server })}</p>}
      </div>
      <ErrorNote error={create.error} />
      <Button
        type="submit"
        variant="primary"
        className="justify-self-start"
        disabled={!ready}
        busy={create.isPending}
      >
        {t('generate.video.start')}
      </Button>
    </form>
  )
}

function Option({
  label,
  help,
  children,
}: {
  label: string
  help?: string
  children: ReactNode
}) {
  return (
    <div className="grid content-start gap-1.5">
      <p aria-hidden="true" className="text-sm font-medium">
        {label}
      </p>
      <div className="-ml-1 w-fit rounded-tk border border-line p-0.5">{children}</div>
      {help && <p className="max-w-xs text-xs text-muted">{help}</p>}
    </div>
  )
}
