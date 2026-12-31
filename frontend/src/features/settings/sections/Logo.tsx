import { useEffect, useMemo, useRef, useState } from 'react'

import { pickFile } from '../../../api/bridge'
import { useLogo, useRemoveLogo, useSetLogo } from '../../../api/branding'
import { useCaptionStyles, type Ratio } from '../../../api/clips'
import type { Settings } from '../../../api/settings'
import { Button, ErrorNote, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Choice, Slider } from '../../customise/controls'
import { BrandingOverlay } from '../../editor/branding/BrandingOverlay'
import { safeArea } from '../../editor/branding/layout'
import { CaptionOverlay } from '../../editor/captions/CaptionOverlay'
import { RATIOS } from '../../editor/framing'
import { Group } from '../fields'
import { useSave } from '../save'

type Look = Settings['branding']

const CORNERS = ['top-left', 'top-right', 'bottom-left', 'bottom-right'] as const
const SHAPES = ['9:16', '1:1', '16:9'] as const
/** A slider moves in many small steps. Only where it comes to rest is saved. */
const SAVE_DELAY_MS = 400

const percent = (value: number) => `${Math.round(value * 100)}%`

export function Logo() {
  const { t } = useI18n()
  const logo = useLogo()
  const choose = useSetLogo()
  const remove = useRemoveLogo()
  const { settings, save } = useSave()

  const pick = async () => {
    const path = await pickFile([{ name: t('branding.file.type'), extensions: ['png'] }])
    if (path) choose.mutate(path)
  }

  return (
    <>
      <Group title={t('branding.file')} intro={t('branding.file.intro')}>
        <div className="flex flex-wrap items-center gap-4">
          {logo.data && (
            <img
              src={logo.data.url}
              alt={t('branding.file.current')}
              className="h-16 max-w-48 rounded-tk border border-line bg-[repeating-conic-gradient(var(--tk-muted)_0_25%,var(--tk-surface)_0_50%)] bg-[length:1rem_1rem] object-contain p-1"
            />
          )}
          <Button
            variant={logo.data ? 'secondary' : 'primary'}
            busy={choose.isPending}
            onClick={() => void pick()}
          >
            {t(logo.data ? 'branding.file.replace' : 'branding.file.choose')}
          </Button>
          {logo.data && (
            <Button variant="quiet" busy={remove.isPending} onClick={() => remove.mutate()}>
              {t('branding.file.remove')}
            </Button>
          )}
        </div>
        <ErrorNote error={choose.error ?? remove.error ?? logo.error} />
      </Group>
      {logo.data && (
        <>
          <Group title={t('branding.look')}>
            <LookSettings url={logo.data.url} saved={settings.branding} />
          </Group>
          <Group title={t('branding.default')}>
            <Toggle
              label={t('branding.default.label')}
              help={t('branding.default.help')}
              checked={settings.branding.logo_default}
              onChange={(logo_default) => save({ branding: { logo_default } })}
            />
          </Group>
        </>
      )}
    </>
  )
}

function LookSettings({ url, saved }: { url: string; saved: Look }) {
  const { t } = useI18n()
  const { save } = useSave()
  const [draft, setDraft] = useState<Partial<Look>>({})
  const [shape, setShape] = useState<Ratio>('9:16')
  const look = { ...saved, ...draft }

  const send = useRef(() => {})
  useEffect(() => {
    send.current = () => {
      if (Object.keys(draft).length) save({ branding: draft }, () => setDraft({}))
    }
  })
  useEffect(() => {
    if (!Object.keys(draft).length) return
    const timer = setTimeout(() => send.current(), SAVE_DELAY_MS)
    return () => clearTimeout(timer)
  }, [draft])

  const change = (part: Partial<Look>) => setDraft((current) => ({ ...current, ...part }))

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_14rem] items-start gap-6 max-[36rem]:grid-cols-1">
      <div className="grid gap-5">
        <Choice
          label={t('branding.shape')}
          value={shape}
          onChange={setShape}
          options={SHAPES.map((value) => ({ value, label: value }))}
        />
        <Slider
          label={t('branding.size')}
          min={0.05}
          max={0.5}
          step={0.01}
          value={look.logo_size}
          shown={percent(look.logo_size)}
          onChange={(logo_size) => change({ logo_size })}
        />
        <Slider
          label={t('branding.margin')}
          min={0}
          max={0.15}
          step={0.01}
          value={look.logo_margin}
          shown={percent(look.logo_margin)}
          onChange={(logo_margin) => change({ logo_margin })}
        />
        <Slider
          label={t('branding.opacity')}
          min={0.1}
          max={1}
          step={0.05}
          value={look.logo_opacity}
          shown={percent(look.logo_opacity)}
          onChange={(logo_opacity) => change({ logo_opacity })}
        />
        <fieldset>
          <legend className="mb-2 text-sm font-medium">{t('branding.corner')}</legend>
          <div className="grid w-fit grid-cols-2 gap-1.5">
            {CORNERS.map((corner) => (
              <label key={corner} className="segment border border-line text-center">
                <input
                  type="radio"
                  name="logo-corner"
                  className="sr-only"
                  checked={look.logo_corner === corner}
                  onChange={() => change({ logo_corner: corner })}
                />
                {t(`branding.corner.${corner}`)}
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      <Sample url={url} look={look} shape={shape} />
    </div>
  )
}

/** Where the logo lands, with a caption in the style of new clips. */
function Sample({ url, look, shape }: { url: string; look: Look; shape: Ratio }) {
  const { t } = useI18n()
  const { settings } = useSave()
  const styles = useCaptionStyles().data
  const style = styles?.find(({ id }) => id === settings.export.caption_style) ?? styles?.[0]
  const frame = RATIOS[shape]
  const safe = safeArea(frame)
  const sample = t('branding.sample')
  const words = useMemo(
    () =>
      sample.split(' ').map((text, index) => ({ index, text, start: index, end: index + 0.9 })),
    [sample],
  )
  const branding = useMemo(
    () => ({
      logo: look.logo && {
        url,
        opacity: look.logo_opacity,
        look: {
          width: look.logo.width,
          height: look.logo.height,
          size: look.logo_size,
          margin: look.logo_margin,
          corner: look.logo_corner,
        },
      },
      title: '',
      titleAtStart: false,
    }),
    [url, look.logo, look.logo_opacity, look.logo_size, look.logo_margin, look.logo_corner],
  )
  const covered = [
    { inset: `0 0 ${100 - safe.top * 100}% 0` },
    { inset: `${100 - safe.bottom * 100}% 0 0 0` },
    { inset: `${safe.top * 100}% ${100 - safe.left * 100}% ${safe.bottom * 100}% 0` },
    { inset: `${safe.top * 100}% 0 ${safe.bottom * 100}% ${100 - safe.right * 100}%` },
  ]

  return (
    <figure className="grid gap-2">
      <div
        role="img"
        aria-label={t('branding.preview')}
        className="relative overflow-hidden rounded-tk border border-line bg-[linear-gradient(160deg,color-mix(in_oklab,var(--tk-muted)_70%,var(--tk-bg)),color-mix(in_oklab,var(--tk-muted)_20%,var(--tk-bg)))]"
        style={{ aspectRatio: `${frame.width} / ${frame.height}` }}
      >
        {safe.top > 0 &&
          covered.map((area) => (
            <span key={area.inset} className="absolute bg-[repeating-linear-gradient(135deg,var(--tk-bg)_0_2px,transparent_2px_9px)]" style={area} />
          ))}
        {style && (
          <>
            <BrandingOverlay
              branding={branding}
              time={0}
              words={words}
              style={style}
              position={null}
              frame={frame}
              className="absolute inset-0 size-full"
            />
            <CaptionOverlay
              caption={{ group: words.slice(0, style.words_per_line), active: 0 }}
              time={0.5}
              style={style}
              position={null}
              frame={frame}
              className="absolute inset-0 size-full"
            />
          </>
        )}
      </div>
      <figcaption className="text-xs text-muted">
        {t(safe.top > 0 ? 'branding.preview.covered' : 'branding.preview.free')}
      </figcaption>
    </figure>
  )
}
