import { useEffect, useId, useState, type InputHTMLAttributes, type ReactNode } from 'react'

import { openExternal } from '../../api/bridge'
import { Button, Field, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { checkNumber, type Problem } from './validate'

/** A few settings that belong together, with a heading. */
export function Group({
  title,
  intro,
  children,
}: {
  title: string
  intro?: string
  children: ReactNode
}) {
  const id = useId()
  return (
    <section
      aria-labelledby={id}
      className="grid gap-5 border-t border-line pt-6 first:border-0 first:pt-0"
    >
      <div>
        <h2 id={id} className="font-display text-base font-semibold">
          {title}
        </h2>
        {intro && <p className="mt-1 text-sm text-muted">{intro}</p>}
      </div>
      {children}
    </section>
  )
}

/** Options few people need, closed until asked for. */
export function More({ label, children }: { label: string; children: ReactNode }) {
  return (
    <details className="group">
      <summary className="w-fit cursor-pointer rounded-tk text-sm font-medium text-muted hover:text-text">
        {label}
      </summary>
      <div className="mt-4 grid gap-5">{children}</div>
    </details>
  )
}

export function Note({ children }: { children: ReactNode }) {
  return (
    <div className="grid gap-2 rounded-tk border border-line bg-surface px-4 py-3 text-sm">
      {children}
    </div>
  )
}

export function LinkButton({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Button onClick={() => void openExternal(href)}>
      {children}
      <span aria-hidden="true">↗</span>
    </Button>
  )
}

/** Text that is saved when the user leaves the field or presses Enter, if it is valid. */
export function TextSetting({
  label,
  help,
  value,
  check,
  onSave,
  ...input
}: {
  label: string
  help?: string
  value: string
  check: (text: string) => Problem
  onSave: (text: string) => void
} & Omit<InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange' | 'onBlur'>) {
  const { t } = useI18n()
  const [draft, setDraft] = useState(value)
  const [problem, setProblem] = useState<Problem>(null)
  useEffect(() => {
    setDraft(value)
    setProblem(null)
  }, [value])

  const commit = () => {
    const text = draft.trim()
    const found = check(text)
    setProblem(found)
    if (!found && text !== value) onSave(text)
  }

  return (
    <Field label={label} help={help} error={problem ? t(problem.key, problem.params) : undefined}>
      {(props) => (
        <TextInput
          {...input}
          {...props}
          value={draft}
          aria-invalid={problem !== null}
          onChange={(event) => {
            setDraft(event.target.value)
            if (problem) setProblem(check(event.target.value.trim()))
          }}
          onBlur={commit}
          onKeyDown={(event) => event.key === 'Enter' && commit()}
        />
      )}
    </Field>
  )
}

export function NumberSetting({
  value,
  min,
  max,
  onSave,
  ...props
}: {
  label: string
  help?: string
  value: number
  min: number
  max: number
  onSave: (value: number) => void
}) {
  return (
    <TextSetting
      {...props}
      value={String(value)}
      check={(text) => checkNumber(text, min, max)}
      onSave={(text) => onSave(Number(text))}
      inputMode="numeric"
      className="max-w-28"
    />
  )
}

export interface Choice<T extends string> {
  value: T
  label: string
  help?: string
  /** Shown above the label, such as a preview. */
  preview?: ReactNode
  /** Shown below the chosen option. */
  details?: ReactNode
}

/** Radio buttons as rows or tiles, with room for an explanation. */
export function Choices<T extends string>({
  label,
  value,
  options,
  onChange,
  tiles = false,
}: {
  label: string
  value: T
  options: Choice<T>[]
  onChange: (value: T) => void
  tiles?: boolean
}) {
  const name = useId()
  return (
    <fieldset>
      <legend className="sr-only">{label}</legend>
      <div className={tiles ? 'grid grid-cols-3 gap-3' : 'grid gap-2'}>
        {options.map((option) => {
          const checked = option.value === value
          const id = `${name}-${option.value}`
          return (
            <div
              key={option.value}
              className={`rounded-tk border bg-surface ${checked ? 'border-accent' : 'border-line hover:border-muted'}`}
            >
              <label
                className={`flex cursor-pointer gap-3 p-3.5 ${option.preview ? 'flex-col' : 'items-start'}`}
              >
                {option.preview}
                <span className="flex items-start gap-3">
                  <input
                    type="radio"
                    name={name}
                    checked={checked}
                    aria-labelledby={id}
                    aria-describedby={option.help ? `${id}-help` : undefined}
                    onChange={() => onChange(option.value)}
                    className="mt-1 accent-accent"
                  />
                  <span>
                    <span id={id} className="block text-sm font-medium">
                      {option.label}
                    </span>
                    {option.help && (
                      <span id={`${id}-help`} className="mt-0.5 block text-xs text-muted">
                        {option.help}
                      </span>
                    )}
                  </span>
                </span>
              </label>
              {checked && option.details && (
                <div className="grid gap-5 border-t border-line p-4">{option.details}</div>
              )}
            </div>
          )
        })}
      </div>
    </fieldset>
  )
}
