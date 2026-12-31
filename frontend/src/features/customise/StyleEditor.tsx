import type { ReactNode } from 'react'

import {
  newUserId,
  STYLE_LIMITS,
  useStyleActions,
  type CaptionFont,
} from '../../api/customise'
import type { CaptionStyle } from '../../api/clips'
import { useUpdateSettings } from '../../api/settings'
import { Button, ErrorNote, Field, Select, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'
import { RATIOS } from '../editor/framing'
import { safeArea } from '../editor/safeArea'
import { Choice, ColorField, EditorHeading, Group, isName, NameField, Slider } from './controls'
import { useCustomise } from './CustomiseProvider'
import { StylePreview } from './StylePreview'

/**
 * CSS sizes a font by its em square, libass by the height of its line. The factor is
 * unitsPerEm / (usWinAscent + usWinDescent) of the font files in src/fonts. The backend
 * sends the same value with saved styles.
 */
const FONTS: Record<CaptionFont, number> = {
  Anton: 0.576901,
  Inter: 0.699215,
  Archivo: 0.662252,
}

const DEFAULT_ACCENT = '#FFE500'
const DEFAULT_BOX = { color: '#000000', opacity: 0.8 }

const percent = (value: number) => `${Math.round(value * 100)}%`

export function StyleEditor() {
  const { t, language } = useI18n()
  const { styleDraft, setStyleDraft } = useCustomise()
  const { save } = useStyleActions()
  const update = useUpdateSettings()
  if (!styleDraft) return null

  const { item: style, original, isNew } = styleDraft
  const change = (part: Partial<CaptionStyle>) =>
    setStyleDraft({ ...styleDraft, item: { ...style, ...part } })
  const changed = JSON.stringify(style) !== JSON.stringify(original)

  const saveDraft = async () => {
    await save.mutateAsync({ ...style, name: style.name.trim() })
    // Someone who makes a new style wants to use it.
    if (isNew) await update.mutateAsync({ export: { caption_style: style.id } })
    setStyleDraft(null)
  }

  const slider = (
    field: 'size' | 'position' | 'outline_width' | 'shadow' | 'words_per_line' | 'scale_percent',
    step: number,
    shown: (value: number) => string,
  ) => (
    <Slider
      label={t(`customise.style.${field}`)}
      {...STYLE_LIMITS[field]}
      step={step}
      value={style[field]}
      shown={shown(style[field])}
      onChange={(value) => change({ [field]: value })}
    />
  )
  const plain = (value: number) => value.toLocaleString(language)

  return (
    <div className="grid gap-6">
      <EditorHeading level={2}>{t(isNew ? 'customise.style.editNew' : 'customise.style.edit')}</EditorHeading>
      <div className="grid grid-cols-[10rem_minmax(0,1fr)] items-start gap-6 max-[30rem]:grid-cols-1">
        <div className="sticky top-6 max-[30rem]:static max-[30rem]:w-40">
          <StylePreview style={style} />
        </div>
        <div className="grid gap-6">
          <NameField value={style.name} onChange={(name) => change({ name })} />

          <Group title={t('customise.style.text')}>
            <Columns>
              <Field label={t('customise.style.font')}>
                {(props) => (
                  <Select
                    {...props}
                    value={style.font}
                    onChange={(event) => {
                      const font = event.target.value as CaptionFont
                      change({ font, css_font_scale: FONTS[font] })
                    }}
                  >
                    {Object.keys(FONTS).map((font) => (
                      <option key={font}>{font}</option>
                    ))}
                  </Select>
                )}
              </Field>
              {slider('size', 0.002, (value) => `${plain(Math.round(value * 1000) / 10)}%`)}
              {slider('words_per_line', 1, plain)}
              {slider('position', 0.01, percent)}
              {style.position < safeArea(RATIOS['9:16']).bottom && (
                <p className="col-span-full text-xs text-muted">{t('customise.style.covered')}</p>
              )}
              <Toggle
                label={t('customise.style.all_caps')}
                checked={style.all_caps}
                onChange={(all_caps) => change({ all_caps })}
              />
              <Toggle
                label={t('customise.style.bold')}
                help={style.font === 'Anton' ? t('customise.style.bold.oneWeight') : undefined}
                checked={style.bold && style.font !== 'Anton'}
                disabled={style.font === 'Anton'}
                onChange={(bold) => change({ bold })}
              />
            </Columns>
          </Group>

          <Group title={t('customise.style.colors')}>
            <Columns>
              <ColorField
                label={t('customise.style.primary')}
                value={style.primary}
                onChange={(primary) => change({ primary })}
              />
              <ColorField
                label={t('customise.style.outline')}
                value={style.outline}
                onChange={(outline) => change({ outline })}
              />
              {slider('outline_width', 0.5, plain)}
              {slider('shadow', 0.5, plain)}
            </Columns>
            <Toggle
              label={t('customise.style.useBox')}
              checked={style.box !== null}
              onChange={(on) => change({ box: on ? (original.box ?? DEFAULT_BOX) : null })}
            />
            {style.box && (
              <Columns>
                <ColorField
                  label={t('customise.style.box')}
                  value={style.box.color}
                  onChange={(color) => change({ box: { ...style.box!, color } })}
                />
                <Slider
                  label={t('customise.style.opacity')}
                  min={0}
                  max={1}
                  step={0.05}
                  value={style.box.opacity}
                  shown={percent(style.box.opacity)}
                  onChange={(opacity) => change({ box: { ...style.box!, opacity } })}
                />
              </Columns>
            )}
          </Group>

          <Group title={t('customise.style.motion')}>
            <Choice
              label={t('customise.style.animation')}
              value={style.animation}
              options={(['none', 'scale', 'karaoke'] as const).map((animation) => ({
                value: animation,
                label: t(`customise.style.animation.${animation}`),
              }))}
              onChange={(animation) =>
                change({
                  animation,
                  accent: animation === 'none' ? null : (style.accent ?? original.accent ?? DEFAULT_ACCENT),
                })
              }
            />
            {style.accent !== null && (
              <Columns>
                <ColorField
                  label={t('customise.style.accent')}
                  value={style.accent}
                  onChange={(accent) => change({ accent })}
                />
                {style.animation === 'scale' &&
                  slider('scale_percent', 1, (value) => `${value - 100}%`)}
              </Columns>
            )}
          </Group>
        </div>
      </div>

      <ErrorNote error={save.error ?? update.error} />
      <div className="sticky bottom-0 flex flex-wrap gap-2 border-t border-line bg-bg py-4">
        <Button
          variant="primary"
          busy={save.isPending || update.isPending}
          disabled={!isName(style.name)}
          // The error shows above, and the draft is still there to try again.
          onClick={() => void saveDraft().catch(() => undefined)}
        >
          {t('customise.style.save')}
        </Button>
        <Button onClick={() => setStyleDraft(null)}>{t('customise.cancel')}</Button>
        <div className="ml-auto flex flex-wrap gap-2">
          {!isNew && (
            <Button
              variant="quiet"
              onClick={() => {
                const copy = { ...style, id: newUserId() }
                setStyleDraft({ item: copy, original: copy, isNew: true })
              }}
            >
              {t('customise.saveCopy')}
            </Button>
          )}
          <Button
            variant="quiet"
            disabled={!changed}
            onClick={() => setStyleDraft({ ...styleDraft, item: original })}
          >
            {t('customise.reset')}
          </Button>
        </div>
      </div>
    </div>
  )
}

function Columns({ children }: { children: ReactNode }) {
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(12rem,1fr))] items-start gap-x-6 gap-y-5">
      {children}
    </div>
  )
}
