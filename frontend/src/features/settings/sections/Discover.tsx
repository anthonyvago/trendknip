import { useMemo } from 'react'

import { Field, Select, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Group, More } from '../fields'
import { REGIONS } from '../regions'
import { useSave } from '../save'
import { YoutubeKey, YoutubeKeyGuide } from '../YoutubeKey'

const INTERVALS = [2, 3, 4, 6] as const
const SHORT_LIMITS_MIN = [0, 1, 3, 5, 10]

export function Discover() {
  const { t, language } = useI18n()
  const { settings, save } = useSave()
  const { discover } = settings
  const regions = useMemo(() => {
    const names = new Intl.DisplayNames([language], { type: 'region' })
    return REGIONS.map((code) => ({ code, name: names.of(code) ?? code })).sort((a, b) =>
      a.name.localeCompare(b.name, language),
    )
  }, [language])
  const minutes = discover.hide_shorter_than_s / 60
  const limits = SHORT_LIMITS_MIN.includes(minutes) ? SHORT_LIMITS_MIN : [...SHORT_LIMITS_MIN, minutes]

  return (
    <>
      <Group title={t('settings.youtube.key')} intro={t('settings.youtube.why')}>
        <YoutubeKey />
        <More label={t('settings.youtube.how')}>
          <YoutubeKeyGuide />
        </More>
      </Group>
      <Group title={t('settings.discover.feed')}>
        <div className="grid items-start gap-5 sm:grid-cols-2">
          <Field label={t('settings.discover.region')} help={t('settings.discover.region.help')}>
            {(props) => (
              <Select
                {...props}
                value={discover.region}
                onChange={(event) => save({ discover: { region: event.target.value } })}
              >
                {regions.map(({ code, name }) => (
                  <option key={code} value={code}>
                    {name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field
            label={t('settings.discover.interval')}
            help={t('settings.discover.interval.help')}
          >
            {(props) => (
              <Select
                {...props}
                value={discover.interval_hours}
                onChange={(event) => {
                  const hours = INTERVALS.find((item) => item === Number(event.target.value))
                  save({ discover: { interval_hours: hours } })
                }}
              >
                {INTERVALS.map((hours) => (
                  <option key={hours} value={hours}>
                    {t('settings.discover.interval.hours', { hours })}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
      </Group>
      <Group title={t('settings.discover.hide')}>
        <Field label={t('settings.discover.short')} help={t('settings.discover.short.help')}>
          {(props) => (
            <Select
              {...props}
              className="max-w-72"
              value={minutes}
              onChange={(event) =>
                save({ discover: { hide_shorter_than_s: Number(event.target.value) * 60 } })
              }
            >
              {limits.map((limit) => (
                <option key={limit} value={limit}>
                  {limit === 0
                    ? t('settings.discover.short.none')
                    : t('settings.discover.short.minutes', { count: limit })}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Toggle
          label={t('settings.discover.live')}
          help={t('settings.discover.live.help')}
          checked={discover.hide_live}
          onChange={(hide_live) => save({ discover: { hide_live } })}
        />
      </Group>
    </>
  )
}
