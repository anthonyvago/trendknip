import type { ReactNode, TextareaHTMLAttributes } from 'react'

import { ApiError } from '../../api/client'
import { Card, Field, useErrorText } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'

/** Explains an error in the words of this screen, or in general if it has none. */
export function usePublishErrorText() {
  const { t } = useI18n()
  const general = useErrorText()
  return (error: unknown): string => {
    const code = error instanceof ApiError ? error.code : String(error)
    const key = `publish.error.${code}`
    return hasMessage(key) ? t(key) : general(error)
  }
}

export function PublishError({ error, children }: { error: unknown; children?: ReactNode }) {
  const text = usePublishErrorText()
  if (!error) return null
  return (
    <div role="alert" className="grid gap-3 rounded-tk border border-bad px-4 py-3 text-sm">
      <p>{text(error)}</p>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  )
}

/** One step of preparing a post. */
export function Step({
  title,
  help,
  action,
  children,
}: {
  title: string
  help?: string
  action?: ReactNode
  children: ReactNode
}) {
  return (
    <Card className="grid grid-cols-1 gap-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 tabIndex={-1} className="font-display text-lg font-semibold">
            {title}
          </h2>
          {help && <p className="text-sm text-muted">{help}</p>}
        </div>
        {action}
      </div>
      {children}
    </Card>
  )
}

export function TextArea({
  className = '',
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={`input resize-y aria-invalid:border-bad ${className}`} {...props} />
}

/** A `Field` that marks its control as wrong, so submitting can move the focus to it. */
export function CheckedField({
  error,
  children,
  ...props
}: {
  label: string
  help?: string
  error?: string
  children: (control: {
    id: string
    'aria-describedby': string | undefined
    'aria-invalid': boolean
  }) => ReactNode
}) {
  return (
    <Field error={error} {...props}>
      {(control) => children({ ...control, 'aria-invalid': error !== undefined })}
    </Field>
  )
}
