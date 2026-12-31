import { useId, useState, type ReactNode } from 'react'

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
  notice?: string
  startsOpen?: boolean
  children: ReactNode
}) {
  const id = useId()
  const [open, setOpen] = useState(() => {
    const choice = remembered()[name]
    return typeof choice === 'boolean' ? choice : startsOpen && window.innerHeight >= TALL_PX
  })
  const toggle = () => {
    localStorage.setItem(KEY, JSON.stringify({ ...remembered(), [name]: !open }))
    setOpen(!open)
  }
  return (
    <section className="shrink-0 border-t border-line" aria-labelledby={`${id}-title`}>
      <h2>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={`${id}-content`}
          onClick={toggle}
          className="flex w-full cursor-pointer items-center gap-2 px-4 py-2.5 text-left text-sm outline-offset-[-2px] hover:bg-surface"
        >
          <span id={`${id}-title`} className="shrink-0 font-semibold">
            {title}
          </span>
          <span className="min-w-0 flex-1 truncate text-right text-xs text-muted">
            {!open && summary}
          </span>
          <Icon name={open ? 'fold' : 'unfold'} />
        </button>
      </h2>
      {notice && (
        <p role="status" className="px-4 pb-3 text-xs text-bad">
          {notice}
        </p>
      )}
      <div id={`${id}-content`} className={open ? 'grid gap-3 px-4 pb-3' : 'hidden'}>
        {open && children}
      </div>
    </section>
  )
}
