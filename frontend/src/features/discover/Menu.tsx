import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

import { IconButton } from './IconButton'

export interface MenuItem {
  label: string
  onSelect: () => void
}

/** A button that opens a short list of actions above itself. */
export function Menu({
  label,
  hint,
  items,
  children,
}: {
  label: string
  /** Shorter text that shows on hover. */
  hint: string
  items: MenuItem[]
  children: ReactNode
}) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const list = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    list.current?.querySelector('button')?.focus({ preventScroll: true })
    list.current?.scrollIntoView({ block: 'nearest' })
    const closeOutside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    return () => document.removeEventListener('pointerdown', closeOutside)
  }, [open])

  const onKeyDown = (event: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    if (step) {
      const entries = [...(list.current?.querySelectorAll('button') ?? [])]
      const next = entries.indexOf(document.activeElement as HTMLButtonElement) + step
      entries.at(next % entries.length)?.focus()
      event.preventDefault()
    } else if (event.key === 'Escape') {
      setOpen(false)
      button.current?.focus()
    } else if (event.key === 'Tab') {
      setOpen(false)
    }
  }

  return (
    <div ref={root} className="relative">
      <IconButton
        ref={button}
        aria-label={label}
        title={hint}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {children}
      </IconButton>
      {open && (
        <div
          ref={list}
          role="menu"
          aria-label={label}
          onKeyDown={onKeyDown}
          className="absolute right-0 bottom-full z-20 mb-1 grid w-max min-w-44 rounded-tk border border-line bg-surface p-1 shadow-lg"
        >
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              tabIndex={-1}
              className="cursor-pointer rounded-tk px-3 py-2 text-left text-sm hover:bg-bg focus-visible:bg-bg"
              onClick={() => {
                setOpen(false)
                button.current?.focus()
                item.onSelect()
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
