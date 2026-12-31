import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { Icon } from './icons'

const KEY = 'trendknip.editor.sections'
/** In a lower window every section starts folded, so all of them are in view at once. */
const TALL_PX = 700

function remembered(): Record<string, unknown> {
  try {
    return (JSON.parse(localStorage.getItem(KEY) ?? '{}') ?? {}) as Record<string, unknown>
  } catch {
    return {}
  }
}

const remember = (name: string, open: boolean) =>
  localStorage.setItem(KEY, JSON.stringify({ ...remembered(), [name]: open }))

const waiting = new Map<string, () => void>()

/** Open a section from another part of the screen, and go there. */
export const openSection = (name: string) => waiting.get(name)?.()

/** A part of the right-hand column that folds. The user's choice counts for every clip. */
export function Section({
  name,
  title,
  summary,
  notice,
  startsOpen = false,
  children,
}: {
  name: string
  title: string
  /** What is chosen now. Shown while folded. */
  summary: string
  /** Something the user has to know, also while folded. */
  notice?: ReactNode
  startsOpen?: boolean
  children: ReactNode
}) {
  const id = useId()
  const [open, setOpen] = useState(() => {
    const choice = remembered()[name]
    return typeof choice === 'boolean' ? choice : startsOpen && window.innerHeight >= TALL_PX
  })
  const toggle = () => {
    remember(name, !open)
    setOpen(!open)
  }
  const heading = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    waiting.set(name, () => {
      remember(name, true)
      setOpen(true)
      heading.current?.focus({ preventScroll: true })
      // Once the content is there.
      requestAnimationFrame(() => heading.current?.scrollIntoView({ block: 'start' }))
    })
    return () => void waiting.delete(name)
  }, [name])
  return (
    <section className="shrink-0 border-t border-line" aria-labelledby={`${id}-title`}>
      <h2>
        <button
          ref={heading}
          type="button"
          aria-expanded={open}
          aria-controls={`${id}-content`}
          onClick={toggle}
          className="flex w-full cursor-pointer items-center gap-2 px-4 py-2.5 text-left text-sm outline-offset-[-2px] hover:bg-surface"
        >
          {/* In a narrow column the summary goes below the title instead of being cut off. */}
          <span className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-2">
            <span id={`${id}-title`} className="font-semibold">
              {title}
            </span>
            <span className="max-w-full truncate text-xs text-muted">{!open && summary}</span>
          </span>
          <Icon name={open ? 'fold' : 'unfold'} />
        </button>
      </h2>
      {notice && (
        <div role="status" className="px-4 pb-3 text-xs">
          {notice}
        </div>
      )}
      <div id={`${id}-content`} className={open ? 'grid gap-3 px-4 pb-3' : 'hidden'}>
        {open && children}
      </div>
    </section>
  )
}
