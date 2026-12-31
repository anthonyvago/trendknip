import type { Contribution } from '../../api/projects'
import { OriginalNote } from '../../components/OriginalNote'
import { useI18n } from '../../i18n'
import { CONTRIBUTIONS } from './contribution'

/** What the user adds to a video of someone else. Not answering is fine. */
export function ContributionField({
  value,
  disabled,
  onChange,
}: {
  value: Contribution[] | null
  disabled: boolean
  onChange: (value: Contribution[] | null) => void
}) {
  const { t } = useI18n()
  const toggle = (item: Contribution) => {
    const chosen = CONTRIBUTIONS.filter((other) =>
      other === item ? !value?.includes(item) : value?.includes(other),
    )
    onChange(chosen.length ? chosen : null)
  }
  const box = (key: string, label: string, checked: boolean, change: () => void) => (
    <label key={key} className="flex cursor-pointer items-start gap-2.5 text-sm">
      <input
        type="checkbox"
        checked={checked}
        onChange={change}
        className="mt-0.5 size-4 shrink-0 accent-accent"
      />
      {label}
    </label>
  )
  return (
    <fieldset className="grid min-w-0 grid-cols-1 gap-2" disabled={disabled}>
      <legend className="mb-2 text-sm font-medium">{t('rights.contribution')}</legend>
      <OriginalNote />
      {CONTRIBUTIONS.map((item) =>
        box(item, t(`rights.contribution.${item}`), value?.includes(item) ?? false, () => toggle(item)),
      )}
      {box('none', t('rights.contribution.none'), value?.length === 0, () =>
        onChange(value?.length === 0 ? null : []),
      )}
    </fieldset>
  )
}
