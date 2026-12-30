import type { ReactNode } from 'react'

import { Field, Select } from '../../../components/ui'
import { hasMessage, useI18n } from '../../../i18n'
import { BUILTIN_THEMES, selectTheme, type Theme } from '../../../themes/themes'
import { Choices, Group, type Choice } from '../fields'
import { useSave } from '../save'

/** A tiny window in the colours of the theme itself, so not in the active tokens. */
function ThemePreview({ theme }: { theme: Theme }) {
  const { bg, surface, text, muted, accent } = theme.colors
  const bar = (color: string, width: string) => (
    <span className="block h-1 rounded-full" style={{ background: color, width }} />
  )
  return (
    <span
      aria-hidden="true"
      className="grid h-20 grid-cols-[1.75rem_1fr] overflow-hidden border border-line"
      style={{ background: bg, borderRadius: theme.shape.radius }}
    >
      <span className="grid content-start gap-1.5 p-1.5" style={{ background: surface }}>
        {bar(text, '100%')}
        {bar(muted, '70%')}
        {bar(muted, '85%')}
      </span>
      <span className="grid content-between p-2">
        <span className="grid gap-1.5">
          {bar(text, '55%')}
          {bar(muted, '80%')}
        </span>
        <span
          className="block h-3 w-9 justify-self-end"
          style={{ background: accent, borderRadius: theme.shape.radius / 2 }}
        />
      </span>
    </span>
  )
}

export function Appearance() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { appearance, general } = settings

  const themeName = (theme: Theme) => {
    const key = `settings.theme.${theme.id}`
    return hasMessage(key) ? t(key) : theme.name
  }
  const tiles = (themes: readonly Theme[]) =>
    themes.map<Choice<string>>((theme) => ({
      value: theme.id,
      label: themeName(theme),
      preview: <ThemePreview theme={theme} />,
    }))
  const darkThemes = BUILTIN_THEMES.filter((theme) => theme.mode === 'dark')
  const lightThemes = BUILTIN_THEMES.filter((theme) => theme.mode === 'light')

  const setFollow = (follow: boolean) => {
    // Keep the screen as it is now when the user stops following the system.
    const light = matchMedia('(prefers-color-scheme: light)').matches
    const current = selectTheme(appearance, light).id
    save({ appearance: follow ? { follow_system: true } : { follow_system: false, theme: current } })
  }

  return (
    <>
      <Group title={t('settings.language')}>
        <Field label={t('settings.language.label')}>
          {(props) => (
            <Select
              {...props}
              className="max-w-72"
              value={general.language ?? ''}
              onChange={(event) =>
                save({ general: { language: (event.target.value || null) as 'nl' | 'en' | null } })
              }
            >
              <option value="">{t('settings.language.system')}</option>
              <option value="nl">Nederlands</option>
              <option value="en">English</option>
            </Select>
          )}
        </Field>
      </Group>
      <Group title={t('settings.theme')}>
        <Choices
          label={t('settings.theme')}
          value={appearance.follow_system ? 'system' : 'fixed'}
          onChange={(value) => setFollow(value === 'system')}
          options={[
            {
              value: 'system',
              label: t('settings.theme.follow'),
              help: t('settings.theme.follow.help'),
            },
            { value: 'fixed', label: t('settings.theme.fixed') },
          ]}
        />
        {appearance.follow_system ? (
          <>
            <ThemeRow label={t('settings.theme.when_light')}>
              <Choices
                tiles
                label={t('settings.theme.when_light')}
                value={selectTheme(appearance, true).id}
                options={tiles(lightThemes)}
                onChange={(id) => save({ appearance: { light_theme: id } })}
              />
            </ThemeRow>
            <ThemeRow label={t('settings.theme.when_dark')}>
              <Choices
                tiles
                label={t('settings.theme.when_dark')}
                value={selectTheme(appearance, false).id}
                options={tiles(darkThemes)}
                onChange={(id) => save({ appearance: { dark_theme: id } })}
              />
            </ThemeRow>
          </>
        ) : (
          <Choices
            tiles
            label={t('settings.theme.fixed')}
            value={selectTheme(appearance, false).id}
            options={tiles(BUILTIN_THEMES)}
            onChange={(id) => save({ appearance: { theme: id } })}
          />
        )}
      </Group>
    </>
  )
}

function ThemeRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-2">
      <p className="text-sm font-medium">{label}</p>
      {children}
    </div>
  )
}
