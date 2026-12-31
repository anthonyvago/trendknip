/** A row of buttons of which one is active. */
export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: { value: T; label: string }[]
  onChange: (value: T) => void
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          onClick={() => onChange(option.value)}
          className="cursor-pointer rounded-tk border border-transparent px-3 py-1.5 text-sm font-medium text-muted hover:text-text aria-pressed:border-line aria-pressed:bg-bg aria-pressed:text-text"
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
