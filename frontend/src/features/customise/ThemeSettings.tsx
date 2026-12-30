import { useEffect } from 'react'

import { newUserId, useThemeActions } from '../../api/customise'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { Button, ErrorNote, Toggle } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { contrastWarnings, isUsable } from '../../themes/contrast'
import { isBuiltin, selectTheme, type Theme } from '../../themes/themes'
import { useCustomise, useSystemIsLight } from './CustomiseProvider'
import { CardAction, Gallery, PickCard } from './PickCard'
import { useCopyName, useSharing } from './sharing'
import { ThemeEditor } from './ThemeEditor'
import { ThemeSample } from './ThemeSample'
import { choose, chosenId, DEFAULT_APPEARANCE, isDefault } from './themeChoice'

/** Built-in themes have a name in the language of the user. */
export function useThemeName() {
  const { t } = useI18n()
  return ({ id, name }: Pick<Theme, 'id' | 'name'>) => {
    const key = `customise.theme.name.${id}`
    return hasMessage(key) ? t(key) : name
  }
}

/** Choose, make, and share themes. */
export function ThemeSettings() {
  const { themeDraft, setEditorVisible } = useCustomise()
  const editing = themeDraft !== null

  useEffect(() => {
    setEditorVisible(editing)
    return () => setEditorVisible(false)
  }, [editing, setEditorVisible])

  return editing ? <ThemeEditor /> : <ThemeGallery />
}

function ThemeGallery() {
  const { t } = useI18n()
  const appearance = useSettings().data?.appearance
  const update = useUpdateSettings()
  const { themes, setThemeDraft } = useCustomise()
  const actions = useThemeActions()
  const sharing = useSharing('theme', actions)
  const systemIsLight = useSystemIsLight()
  const themeName = useThemeName()
  const copyName = useCopyName()

  if (!appearance) return null
  const save = (change: Partial<typeof appearance>) => update.mutate({ appearance: change })

  const follow = (follow_system: boolean) =>
    // Without the system, the theme on screen stays: switching it off changes nothing else.
    save({ follow_system, theme: selectTheme(appearance, systemIsLight, themes).id })

  const contrastNote = (colors: Theme['colors']) => {
    if (!isUsable(colors)) return t('customise.theme.unreadable')
    return contrastWarnings(colors).length > 0 ? t('customise.theme.lowContrast') : undefined
  }

  const editCopy = (theme: Theme) => {
    const copy = { ...theme, id: newUserId(), name: copyName(themeName(theme)) }
    setThemeDraft({ item: copy, original: copy, isNew: true })
  }

  return (
    <div className="grid gap-6">
      <p className="max-w-prose text-sm text-muted">{t('customise.theme.intro')}</p>
      <Toggle
        label={t('customise.theme.follow')}
        help={t('customise.theme.follow.help')}
        checked={appearance.follow_system}
        onChange={follow}
      />
      {(['dark', 'light'] as const).map((mode) => (
        <Gallery key={mode} label={t(`customise.theme.${mode}`)}>
          {themes
            .filter((theme) => theme.mode === mode)
            .map((theme) => {
              const name = themeName(theme)
              const action = (key: 'editCopy' | 'edit' | 'export' | 'delete', run: () => void) => {
                const label = t(`customise.${key}`)
                return (
                  <CardAction
                    label={label}
                    description={t('customise.actionFor', { action: label, name })}
                    onClick={run}
                  />
                )
              }
              return (
                <PickCard
                  key={theme.id}
                  // One choice for the whole app, or one for each group.
                  group={appearance.follow_system ? `theme-${mode}` : 'theme'}
                  name={name}
                  note={contrastNote(theme.colors)}
                  disabled={!isUsable(theme.colors)}
                  checked={chosenId(appearance, mode) === theme.id}
                  onChoose={() => save(choose(appearance, theme))}
                  picture={<ThemeSample theme={theme} />}
                >
                  {isBuiltin(theme.id) ? (
                    action('editCopy', () => editCopy(theme))
                  ) : (
                    <>
                      {action('edit', () =>
                        setThemeDraft({ item: theme, original: theme, isNew: false }),
                      )}
                      {action('export', () => void sharing.exportFile(theme))}
                      {action('delete', () => sharing.askRemove(theme))}
                    </>
                  )}
                </PickCard>
              )
            })}
        </Gallery>
      ))}
      {sharing.notices}
      <ErrorNote error={update.error} />
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => void sharing.importFile()}>{t('customise.theme.import')}</Button>
        {!isDefault(appearance) && (
          <Button variant="quiet" onClick={() => save(DEFAULT_APPEARANCE)}>
            {t('customise.theme.restore')}
          </Button>
        )}
      </div>
    </div>
  )
}
