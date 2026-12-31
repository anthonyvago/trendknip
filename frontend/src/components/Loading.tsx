import { useEffect, useState } from 'react'

/** Shorter waits go by without a word, because a text that flashes is worse than nothing. */
const DELAY_MS = 300

/** Says what is being loaded, once that takes a moment. */
export function Loading({ text, className = 'p-8 text-sm text-muted' }: { text: string; className?: string }) {
  const [late, setLate] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => setLate(true), DELAY_MS)
    return () => clearTimeout(timer)
  }, [])
  return (
    <p role="status" className={`${className} empty:hidden`}>
      {late && text}
    </p>
  )
}
