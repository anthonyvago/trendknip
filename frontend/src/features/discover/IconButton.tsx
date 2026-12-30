import { forwardRef, type ButtonHTMLAttributes } from 'react'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { 'aria-label': string }

/** A small button with only an icon. The label is spoken, and shown on hover. */
export const IconButton = forwardRef<HTMLButtonElement, Props>((props, ref) => (
  <button
    ref={ref}
    type="button"
    title={props['aria-label']}
    className="grid size-8 cursor-pointer place-items-center rounded-tk text-muted hover:bg-surface hover:text-text aria-expanded:bg-surface aria-expanded:text-text aria-pressed:text-accent"
    {...props}
  />
))
IconButton.displayName = 'IconButton'
