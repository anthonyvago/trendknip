import { useId, type ReactNode } from 'react'

/** A picture to choose from a gallery, with its actions below the name. */
export function PickCard({
  group,
  name,
  note,
  checked,
  disabled,
  onChoose,
  picture,
  children,
}: {
  group: string
  name: string
  note?: string
  checked: boolean
  disabled?: boolean
  onChoose: () => void
  picture: ReactNode
  children: ReactNode
}) {
  const id = useId()
  return (
    <div className="grid content-start gap-1">
      <label className="pick-card">
        <input
          type="radio"
          name={group}
          className="sr-only"
          checked={checked}
          disabled={disabled}
          aria-labelledby={id}
          aria-describedby={note ? `${id}-note` : undefined}
          onChange={onChoose}
        />
        {picture}
        <span className="flex items-baseline justify-between gap-2 px-1 text-sm">
          <span id={id} className="truncate font-medium">
            {name}
          </span>
          {note && (
            <span id={`${id}-note`} className="shrink-0 text-xs text-bad">
              {note}
            </span>
          )}
        </span>
      </label>
      <div className="flex flex-wrap gap-x-3 px-3.5">{children}</div>
    </div>
  )
}

export function Gallery({ label, children }: { label: string; children: ReactNode }) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-semibold">{label}</legend>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(13rem,1fr))] gap-4">{children}</div>
    </fieldset>
  )
}

/** The label names the item too, because every card has the same buttons. */
export function CardAction({
  label,
  description,
  onClick,
}: {
  label: string
  description: string
  onClick: () => void
}) {
  return (
    <button type="button" className="link-quiet" aria-label={description} onClick={onClick}>
      {label}
    </button>
  )
}
