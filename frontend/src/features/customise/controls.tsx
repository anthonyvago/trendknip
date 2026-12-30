import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { Field, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { isColor, MAX_NAME, name as checkName, validate } from '../../themes/validation'

/** The editor takes the place of the gallery, so the focus and the view move to its start. */
export function EditorHeading({ level, children }: { level: 2 | 3; children: ReactNode }) {
  const Heading = `h${level}` as const
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => ref.current?.focus(), [])
  return (
    <Heading ref={ref} tabIndex={-1} className="scroll-mt-8 font-display text-lg font-semibold outline-none">
      {children}
    </Heading>
  )
}

/** Holds a gallery or its editor. When the editor closes, the focus returns to the gallery. */
export function EditorPlace({ editing, children }: { editing: boolean; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const wasEditing = useRef(editing)
  useEffect(() => {
    if (wasEditing.current && !editing) ref.current?.focus()
    wasEditing.current = editing
  }, [editing])
  return (
    <div ref={ref} tabIndex={-1} className="scroll-mt-8 outline-none">
      {children}
    </div>
  )
}

export function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="grid gap-4 border-t border-line pt-5">
      <legend className="float-left w-full font-display font-semibold">{title}</legend>
      {children}
    </fieldset>
  )
}

/** A few options side by side. Arrow keys move between them, as in any radio group. */
export function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: { value: T; label: string }[]
  onChange: (value: T) => void
}) {
  const id = useId()
  return (
    <fieldset className="grid content-start gap-1.5">
      <legend className="mb-1.5 text-sm font-medium">{label}</legend>
      <div className="flex w-fit rounded-tk border border-line p-0.5">
        {options.map((option) => (
          <label key={option.value} className="segment">
            <input
              type="radio"
              name={id}
              className="sr-only"
              checked={option.value === value}
              onChange={() => onChange(option.value)}
            />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  shown,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  step: number
  /** The value as the user reads it, such as "110%". */
  shown: string
  onChange: (value: number) => void
}) {
  return (
    <Field label={label}>
      {(props) => (
        <div className="flex items-center gap-3">
          <input
            {...props}
            type="range"
            className="slider"
            min={min}
            max={max}
            step={step}
            value={value}
            aria-valuetext={shown}
            onChange={(event) => onChange(Number(event.target.value))}
          />
          <output htmlFor={props.id} className="w-14 text-right text-sm text-muted tabular-nums">
            {shown}
          </output>
        </div>
      )}
    </Field>
  )
}

/** Accepts what people paste: with or without the hash, and the short form. */
export function readColor(text: string): string | null {
  const digits = text.trim().replace(/^#/, '')
  const full = /^[0-9a-f]{3}$/i.test(digits) ? digits.replace(/./g, '$&$&') : digits
  const hex = `#${full}`.toUpperCase()
  return isColor(hex) ? hex : null
}

export function ColorField({
  label,
  value,
  onChange,
  children,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  /** Shown below the field, such as a warning about contrast. */
  children?: ReactNode
}) {
  const { t } = useI18n()
  const [text, setText] = useState(value)
  const [invalid, setInvalid] = useState(false)

  // The value also changes from outside: the picker, a suggestion, or a reset.
  useEffect(() => {
    setText((current) => (readColor(current) === value ? current : value))
    setInvalid(false)
  }, [value])

  return (
    <div className="grid content-start gap-2">
      <Field label={label} error={invalid ? t('customise.color.invalid') : undefined}>
        {(props) => (
          <div className="flex gap-2">
            <input
              type="color"
              className="color-well"
              aria-label={t('customise.color.pick', { name: label })}
              value={value.toLowerCase()}
              onChange={(event) => onChange(event.target.value.toUpperCase())}
            />
            <TextInput
              {...props}
              className="max-w-28 font-mono uppercase"
              value={text}
              spellCheck={false}
              autoComplete="off"
              maxLength={9}
              aria-invalid={invalid}
              onChange={(event) => {
                setText(event.target.value)
                const color = readColor(event.target.value)
                // Three digits can be the start of six, so the short form waits for the blur.
                if (color && event.target.value.trim().length >= 6) onChange(color)
              }}
              onBlur={() => {
                const color = readColor(text)
                setInvalid(!color)
                if (!color) return
                setText(color)
                onChange(color)
              }}
            />
          </div>
        )}
      </Field>
      {children}
    </div>
  )
}

export const isName = (text: string) => validate(text, checkName).problems.length === 0

export function NameField({ value, onChange }: { value: string; onChange: (name: string) => void }) {
  const { t } = useI18n()
  return (
    <Field label={t('customise.name')} error={isName(value) ? undefined : t('customise.name.invalid')}>
      {(props) => (
        <TextInput
          {...props}
          className="max-w-xs"
          value={value}
          maxLength={MAX_NAME}
          aria-invalid={!isName(value)}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </Field>
  )
}
