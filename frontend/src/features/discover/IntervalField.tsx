import { ApiError } from '../../api/client'
import { useQuota } from '../../api/discover'
import type { Settings } from '../../api/settings'
import { Field, Select } from '../../components/ui'
import { useI18n } from '../../i18n'

export type Interval = Settings['discover']['interval_hours']
const INTERVALS: Interval[] = [2, 3, 4, 6]

/** The interval is refused when the user's topics would need too many searches a day. */
export const isTopicLimit = (error: unknown): error is ApiError =>
  error instanceof ApiError && error.code === 'too_many_topics'

/** How often the feed updates, with the number of topics that fits. */
export function IntervalField({
  value,
  error,
  onChange,
}: {
  value: Interval
  /** Error of the last change. */
  error: unknown
  onChange: (hours: Interval) => void
}) {
  const { t } = useI18n()
  const max = useQuota().data?.max_topics
  const refused = isTopicLimit(error)
    ? t('discover.interval.refused', { max: Number(error.data.max) })
    : undefined
  return (
    <Field label={t('discover.interval')} help={t('discover.interval.help')} error={refused}>
      {(props) => (
        <Select
          {...props}
          value={value}
          aria-invalid={refused !== undefined}
          onChange={(event) => onChange(Number(event.target.value) as Interval)}
        >
          {INTERVALS.map((hours) => (
            <option key={hours} value={hours}>
              {max
                ? t('discover.interval.option', { hours, max: max[hours]! })
                : t('discover.interval.hours', { hours })}
            </option>
          ))}
        </Select>
      )}
    </Field>
  )
}
