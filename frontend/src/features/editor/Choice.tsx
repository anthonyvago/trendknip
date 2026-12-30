import { useId, type ReactNode } from 'react'

export interface Option<T extends string> {
  value: T
  label: string
  content?: ReactNode
}

/** A row of options of which one is chosen. Native radio buttons bring the arrow keys. */
export function Choice<T extends string>({
  label,
  options,
  value,
  onChange,
  className = 'grid-flow-col auto-cols-fr',
}: {
  label: string
  options: Option<T>[]
  value: T
  onChange: (value: T) => void
  className?: string
}) {
  const name = useId()
  return (
    <fieldset className="min-w-0">
      <legend className="sr-only">{label}</legend>
      <div className={`grid gap-1 ${className}`}>
        {options.map((option) => (
          <label
            key={option.value}
            className="relative grid cursor-pointer place-items-center overflow-hidden rounded-tk border border-line px-1.5 py-1.5 text-center text-xs text-muted hover:text-text has-checked:border-accent has-checked:font-semibold has-checked:text-text has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
          >
            <input
              type="radio"
              name={name}
              className="sr-only"
              checked={option.value === value}
              onChange={() => onChange(option.value)}
            />
            {option.content}
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
