import type { Colour } from '../../api/look'

export function ColourField({
  label,
  value,
  onChange,
}: {
  label: string
  value: Colour
  onChange: (value: Colour) => void
}) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-sm">
      <input
        type="color"
        value={value}
        onChange={(event) => onChange(event.target.value.toLowerCase())}
        className="size-8 shrink-0 cursor-pointer rounded-tk border border-line bg-bg p-0.5"
      />
      {label}
    </label>
  )
}
