import { QueryClientContext } from '@tanstack/react-query'
import {
  forwardRef,
  useContext,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
} from 'react'

import { ApiError } from '../api/client'
import type { Settings } from '../api/settings'
import { formatBytes, formatTime } from '../app/format'
import { hasMessage, useI18n } from '../i18n'

type Variant = 'primary' | 'secondary' | 'quiet' | 'danger'

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant
  /** Does nothing for a moment. Unlike a disabled button it keeps the keyboard focus. */
  busy?: boolean
}

/** A `ref` gives the button itself, for screens that move the keyboard focus. */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  {
    variant = 'secondary',
    className = '',
    type = 'button',
    busy = false,
    onClick,
    ...props
  },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={`btn btn-${variant} ${className}`}
      aria-disabled={busy || undefined}
      onClick={busy ? (event) => event.preventDefault() : onClick}
      {...props}
    />
  )
})

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-tk border border-line bg-surface p-5 ${className}`}>
      {children}
    </section>
  )
}

/** Title of a screen with its one main action on the right. */
export function PageHeader({
  title,
  intro,
  children,
}: {
  title: string
  intro?: string
  children?: ReactNode
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="font-display text-2xl font-bold">{title}</h1>
        {intro && <p className="mt-1 max-w-prose text-sm text-muted">{intro}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  )
}

/** Progress from 0 to 1, or an indeterminate bar when the value is unknown. */
export function ProgressBar({ value, label }: { value: number | null; label: string }) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={value === null ? undefined : Math.round(value * 100)}
      className="h-1.5 overflow-hidden rounded-full bg-line"
    >
      <div
        className={`h-full rounded-full bg-accent transition-[width] duration-300 ${value === null ? 'w-1/3 animate-pulse' : ''}`}
        style={value === null ? undefined : { width: `${value * 100}%` }}
      />
    </div>
  )
}

/** Tells what to do next, never just that there is nothing. */
export function EmptyState({
  title,
  text,
  children,
}: {
  title: string
  text: string
  children?: ReactNode
}) {
  return (
    <div className="grid justify-items-center gap-3 rounded-tk border border-dashed border-line px-6 py-14 text-center">
      <h2 className="font-display text-lg font-semibold">{title}</h2>
      <p className="max-w-md text-sm text-muted">{text}</p>
      {children && <div className="mt-2 flex flex-wrap justify-center gap-2">{children}</div>}
    </div>
  )
}

/** Something in the background that failed, such as an analysis or an export. */
export interface Failure {
  error_code: string | null
  /** With a full disk. */
  needed_bytes?: number | null
  free_bytes?: number | null
}

const isFailure = (error: unknown): error is Failure =>
  typeof error === 'object' && error !== null && 'error_code' in error

/** The code of an error from the backend, and what came along with it. */
function readError(error: unknown): { code: string; data: Record<string, unknown> } {
  if (error instanceof ApiError) return { code: error.code, data: error.data }
  if (isFailure(error)) return { code: error.error_code ?? '', data: { ...error } }
  return { code: typeof error === 'string' ? error : '', data: {} }
}

const isDiskFull = (code: string) => code === 'disk_full' || code === 'batch_disk_full'

/** Message key for an error from the backend. Unknown codes get a general message. */
/** An address the way people say it, without http://. */
export const shortAddress = (address: string | null | undefined) =>
  (address ?? '').replace(/^https?:\/\//, '')

export function useErrorText() {
  const { t, language } = useI18n()
  // Only read, never fetched: some errors name the computer that has to be turned on.
  const queries = useContext(QueryClientContext)
  return (error: unknown): string => {
    const { code, data } = readError(error)
    const { paused_until: until, needed_bytes: needed, free_bytes: free } = data
    if (isDiskFull(code) && typeof needed === 'number' && typeof free === 'number') {
      return t(code === 'disk_full' ? 'error.disk_full.space' : 'error.batch_disk_full.space', {
        needed: formatBytes(needed, language),
        free: formatBytes(free, language),
      })
    }
    const settings = queries?.getQueryData<Settings>(['settings'])
    const address = shortAddress(settings?.providers?.ollama?.base_url)
    const time = typeof until === 'string' ? formatTime(until, language) : ''
    const key = `error.${code}`
    return t(hasMessage(key) ? key : 'error.unknown', { time, address })
  }
}

export function ErrorNote({ error, children }: { error: unknown; children?: ReactNode }) {
  const { t } = useI18n()
  const text = useErrorText()
  if (!error) return null
  const diskFull = isDiskFull(readError(error).code)
  return (
    <div role="alert" className="grid gap-3 rounded-tk border border-bad px-4 py-3 text-sm">
      <p>{text(error)}</p>
      {(children || diskFull) && (
        <div className="flex flex-wrap gap-2">
          {children}
          {/* Not a Link: a message can stand outside the router. */}
          {diskFull && (
            <a href="#/settings/storage" className="btn btn-secondary">
              {t('error.disk_full.storage')}
            </a>
          )}
        </div>
      )}
    </div>
  )
}

/** Label, optional help, and error around one control. */
export function Field({
  label,
  help,
  error,
  children,
}: {
  label: string
  help?: string
  error?: string
  children: (props: { id: string; 'aria-describedby': string | undefined }) => ReactNode
}) {
  const id = useId()
  const describedBy = help || error ? `${id}-help` : undefined
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children({ id, 'aria-describedby': describedBy })}
      {describedBy && (
        <p id={describedBy} className={`text-xs ${error ? 'text-bad' : 'text-muted'}`}>
          {error ?? help}
        </p>
      )}
    </div>
  )
}

export function TextInput({ className = '', ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={`input ${className}`} {...props} />
}

export function Select({ className = '', ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={`input ${className}`} {...props} />
}

export function Toggle({
  label,
  help,
  checked,
  onChange,
  disabled,
}: {
  label: string
  help?: string
  checked: boolean
  onChange: (checked: boolean) => void
  disabled?: boolean
}) {
  const id = useId()
  return (
    <div className="flex items-start gap-3">
      <input
        id={id}
        type="checkbox"
        role="switch"
        className="switch"
        checked={checked}
        disabled={disabled}
        aria-describedby={help ? `${id}-help` : undefined}
        onChange={(event) => onChange(event.target.checked)}
      />
      <div>
        <label htmlFor={id} className="text-sm font-medium">
          {label}
        </label>
        {help && (
          <p id={`${id}-help`} className="text-xs text-muted">
            {help}
          </p>
        )}
      </div>
    </div>
  )
}

/** Put the focus back after a dialog, or nearby when the button that opened it is gone. */
function returnFocus(opener: Element | null) {
  if (document.activeElement !== document.body) return
  if (opener instanceof HTMLElement) opener.focus()
  if (document.activeElement !== document.body) return
  const nearby = document.querySelector<HTMLElement>('dialog[open]') ?? document.querySelector('main')
  nearby?.focus()
}

/** Modal built on <dialog>, which handles Escape, the backdrop, and keeping the focus inside. */
export function Dialog({
  title,
  onClose,
  children,
  footer,
  wide = false,
}: {
  title: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
  wide?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const [opener] = useState(() => document.activeElement)
  // A layout effect, because it cleans up while the dialog is still on the page.
  useLayoutEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    dialog.showModal()
    // The browser takes the first control. React's autoFocus comes too early, while
    // the dialog is still closed.
    dialog.querySelector<HTMLElement>('[data-autofocus]')?.focus()
    return () => {
      dialog.close()
      queueMicrotask(() => returnFocus(opener))
    }
  }, [opener])
  return (
    <dialog
      ref={ref}
      tabIndex={-1}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className={`m-auto w-full rounded-tk border border-line bg-surface p-6 text-text backdrop:bg-bg/80 ${
        wide ? 'max-w-4xl' : 'max-w-lg'
      }`}
    >
      <h2 id={titleId} className="font-display text-lg font-semibold">
        {title}
      </h2>
      <div className="mt-3 grid gap-4 text-sm">{children}</div>
      {footer && <div className="mt-6 flex flex-wrap justify-end gap-2">{footer}</div>}
    </dialog>
  )
}
