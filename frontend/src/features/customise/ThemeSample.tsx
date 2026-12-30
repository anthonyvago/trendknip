import type { Theme } from '../../themes/themes'

/** A tiny window in the colours of a theme. Decorative: the name of the theme is next to it. */
export function ThemeSample({ theme }: { theme: Theme }) {
  const { colors } = theme
  const radius = Math.min(theme.shape.radius, 10)
  const line = (color: string, width: string) => (
    <span className="block h-1.5 rounded-full" style={{ background: color, width }} />
  )
  return (
    <span
      aria-hidden="true"
      className="grid h-24 grid-cols-[28%_1fr] overflow-hidden border border-line"
      style={{ background: colors.bg, borderRadius: radius }}
    >
      <span className="grid content-start gap-2 p-2.5" style={{ background: colors.surface }}>
        {line(colors.text, '80%')}
        {line(colors.muted, '60%')}
        {line(colors.muted, '70%')}
      </span>
      <span className="grid content-between p-2.5">
        <span className="grid gap-2">
          {line(colors.text, '70%')}
          {line(colors.muted, '90%')}
        </span>
        <span className="flex items-center justify-between">
          <span className="flex gap-1.5">
            {[colors.good, colors.bad].map((color) => (
              <span key={color} className="size-2 rounded-full" style={{ background: color }} />
            ))}
          </span>
          <span
            className="grid h-5 w-12 place-items-center"
            style={{ background: colors.accent, borderRadius: Math.min(radius, 8) }}
          >
            {line(colors.onAccent, '50%')}
          </span>
        </span>
      </span>
    </span>
  )
}
