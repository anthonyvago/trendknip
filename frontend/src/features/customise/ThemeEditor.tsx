import { newUserId, useThemeActions } from '../../api/customise'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { contrastWarnings, isUsable, type ContrastWarning } from '../../themes/contrast'
import { COLOR_TOKENS, RADIUS, SCALE, type Theme } from '../../themes/themes'
import { Choice, ColorField, Group, isName, NameField, Slider } from './controls'
import { useCustomise } from './CustomiseProvider'
import { choose } from './themeChoice'

/** Save the theme being edited and put it to use. */
function useSaveDraft() {
  const { themeDraft, setThemeDraft } = useCustomise()
  const { save } = useThemeActions()
  const settings = useSettings()
  const update = useUpdateSettings()
  const appearance = settings.data?.appearance

  const saveDraft = async () => {
    if (!themeDraft || !appearance) return
    const theme = { ...themeDraft.item, name: themeDraft.item.name.trim() }
    await save.mutateAsync(theme)
    await update.mutateAsync({ appearance: choose(appearance, theme) })
    setThemeDraft(null)
  }
  return {
    // The error shows on screen, and the draft is still there to try again.
    saveDraft: () => void saveDraft().catch(() => undefined),
    saving: save.isPending || update.isPending,
    error: save.error ?? update.error,
  }
}

const canSave = (theme: Theme) => isName(theme.name) && isUsable(theme.colors)

export function ThemeEditor() {
  const { t } = useI18n()
  const { themeDraft, setThemeDraft } = useCustomise()
  const { saveDraft, saving, error } = useSaveDraft()
  if (!themeDraft) return null

  const { item: theme, original, isNew } = themeDraft
  const change = (part: Partial<Theme>) =>
    setThemeDraft({ ...themeDraft, item: { ...theme, ...part } })
  const setColor = (token: keyof Theme['colors'], value: string) =>
    change({ colors: { ...theme.colors, [token]: value } })
  const warnings = contrastWarnings(theme.colors)
  const changed = JSON.stringify(theme) !== JSON.stringify(original)

  return (
    <div className="grid gap-6">
      <header>
        <h3 className="font-display text-lg font-semibold">
          {t(isNew ? 'customise.theme.editNew' : 'customise.theme.edit')}
        </h3>
        <p className="mt-1 max-w-prose text-sm text-muted">{t('customise.theme.previewNote')}</p>
      </header>

      <div className="flex flex-wrap items-start gap-x-8 gap-y-4">
        <NameField value={theme.name} onChange={(name) => change({ name })} />
        <Choice
          label={t('customise.mode')}
          value={theme.mode}
          options={(['dark', 'light'] as const).map((mode) => ({
            value: mode,
            label: t(`customise.mode.${mode}`),
          }))}
          onChange={(mode) => change({ mode })}
        />
      </div>

      <Sample />

      <Group title={t('customise.colors')}>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-x-6 gap-y-5">
          {COLOR_TOKENS.map((token) => (
            <ColorField
              key={token}
              label={t(`customise.color.${token}`)}
              value={theme.colors[token]}
              onChange={(value) => setColor(token, value)}
            >
              <Warning
                warning={warnings.find((warning) => warning.token === token)}
                onUse={(value) => setColor(token, value)}
              />
            </ColorField>
          ))}
        </div>
      </Group>

      <Group title={t('customise.shape')}>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(15rem,1fr))] gap-x-6 gap-y-5">
          <Slider
            label={t('customise.radius')}
            {...RADIUS}
            step={1}
            value={theme.shape.radius}
            shown={`${theme.shape.radius} px`}
            onChange={(radius) => change({ shape: { radius } })}
          />
          <Slider
            label={t('customise.scale')}
            {...SCALE}
            step={0.05}
            value={theme.type.scale}
            shown={`${Math.round(theme.type.scale * 100)}%`}
            onChange={(scale) => change({ type: { scale } })}
          />
          <Choice
            label={t('customise.density')}
            value={theme.density}
            options={(['comfortable', 'compact'] as const).map((density) => ({
              value: density,
              label: t(`customise.density.${density}`),
            }))}
            onChange={(density) => change({ density })}
          />
        </div>
      </Group>

      <ErrorNote error={error} />
      {!isUsable(theme.colors) && (
        <p role="alert" className="text-sm text-bad">
          {t('customise.theme.unreadable.help')}
        </p>
      )}
      <div className="sticky bottom-0 flex flex-wrap gap-2 border-t border-line bg-bg py-4">
        <Button variant="primary" disabled={saving || !canSave(theme)} onClick={saveDraft}>
          {t('customise.theme.save')}
        </Button>
        <Button onClick={() => setThemeDraft(null)}>{t('customise.cancel')}</Button>
        <div className="ml-auto flex flex-wrap gap-2">
          {!isNew && (
            <Button
              variant="quiet"
              onClick={() => {
                const copy = { ...theme, id: newUserId() }
                setThemeDraft({ item: copy, original: copy, isNew: true })
              }}
            >
              {t('customise.saveCopy')}
            </Button>
          )}
          <Button
            variant="quiet"
            disabled={!changed}
            onClick={() => setThemeDraft({ ...themeDraft, item: original })}
          >
            {t('customise.reset')}
          </Button>
        </div>
      </div>
    </div>
  )
}

/** Every colour at work, also the ones the current screen does not use. */
function Sample() {
  const { t } = useI18n()
  return (
    <section
      aria-label={t('customise.sample')}
      className="grid gap-4 rounded-tk border border-line bg-bg p-4 sm:grid-cols-[1fr_auto]"
    >
      <div className="rounded-tk border border-line bg-surface p-4">
        <p className="font-semibold">{t('customise.sample.title')}</p>
        <p className="mt-1 text-sm text-muted">{t('customise.sample.text')}</p>
        <p className="mt-3 text-sm font-semibold text-accent">{t('customise.sample.link')}</p>
      </div>
      <div className="grid content-center gap-3">
        <span className="btn btn-primary cursor-default">{t('customise.color.onAccent')}</span>
        <span className="flex gap-4 text-sm font-semibold">
          <span className="text-good">{t('customise.sample.good')}</span>
          <span className="text-bad">{t('customise.sample.bad')}</span>
        </span>
      </div>
    </section>
  )
}

function Warning({
  warning,
  onUse,
}: {
  warning: ContrastWarning | undefined
  onUse: (color: string) => void
}) {
  const { t, language } = useI18n()
  if (!warning) return null
  // Rounded down: 4.49 must not show as the 4.5 it does not reach.
  const ratio = (Math.floor(warning.ratio * 10) / 10).toLocaleString(language, {
    minimumFractionDigits: 1,
  })
  const { suggestion } = warning
  return (
    <div role="status" className="grid justify-items-start gap-2 text-xs">
      <p className="text-bad">
        {t('customise.contrast.low', { ratio, on: t(`customise.color.${warning.on}`) })}
      </p>
      {suggestion ? (
        <button
          type="button"
          className="btn btn-secondary min-h-7 px-2 text-xs"
          onClick={() => onUse(suggestion)}
        >
          <span
            className="size-3.5 rounded-full border border-line"
            style={{ background: suggestion }}
          />
          {t('customise.contrast.use', { color: suggestion })}
        </button>
      ) : (
        <p className="text-muted">{t('customise.contrast.impossible')}</p>
      )}
    </div>
  )
}

/** Shown on other screens while a theme is being edited. */
export function ThemeDraftBar() {
  const { t } = useI18n()
  const { themeDraft, setThemeDraft, editorVisible } = useCustomise()
  const { saveDraft, saving, error } = useSaveDraft()
  if (!themeDraft || editorVisible) return null
  return (
    <aside className="fixed right-6 bottom-6 z-40 grid max-w-md gap-3 rounded-tk border border-line bg-surface p-4 shadow-lg">
      <p className="text-sm break-words">
        {t('customise.theme.draftBar', { name: themeDraft.item.name })}
      </p>
      <ErrorNote error={error} />
      <div className="flex gap-2">
        <Button
          variant="primary"
          disabled={saving || !canSave(themeDraft.item)}
          onClick={saveDraft}
        >
          {t('customise.theme.save')}
        </Button>
        <Button onClick={() => setThemeDraft(null)}>{t('customise.discard')}</Button>
      </div>
    </aside>
  )
}
