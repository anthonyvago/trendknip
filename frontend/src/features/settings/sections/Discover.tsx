import { useState } from 'react'

import { useDeleteFeedData } from '../../../api/discover'
import { Button, Dialog, ErrorNote, Field, Select, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { IntervalField } from '../../discover/IntervalField'
import { useRegionOptions } from '../../discover/places'
import { forgetFeed } from '../../discover/session'
import { Group, More } from '../fields'
import { useSave } from '../save'
import { YoutubeKey, YoutubeKeyGuide } from '../YoutubeKey'

const SHORT_LIMITS_MIN = [0, 1, 3, 5, 10]

function DeleteFeedData() {
  const { t } = useI18n()
  const remove = useDeleteFeedData()
  const [asking, setAsking] = useState(false)
  const close = () => {
    setAsking(false)
    remove.reset()
  }

  return (
    <Group title={t('settings.youtube_data')} intro={t('settings.youtube_data.intro')}>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          onClick={() => {
            remove.reset()
            setAsking(true)
          }}
        >
          {t('settings.youtube_data.delete')}
        </Button>
        <p role="status" className="text-sm text-good">
          {remove.isSuccess && t('settings.youtube_data.deleted')}
        </p>
      </div>
      {asking && (
        <Dialog
          title={t('settings.youtube_data.title')}
          onClose={close}
          footer={
            <>
              <Button onClick={close}>{t('settings.cancel')}</Button>
              <Button
                variant="danger"
                disabled={remove.isPending}
                onClick={() =>
                  remove.mutate(undefined, {
                    onSuccess: () => {
                      forgetFeed()
                      setAsking(false)
                    },
                  })
                }
              >
                {t('settings.youtube_data.confirm')}
              </Button>
            </>
          }
        >
          <div>
            <h3 className="font-semibold">{t('settings.youtube_data.goes')}</h3>
            <ul className="mt-1.5 grid list-disc gap-1 pl-5">
              <li>{t('settings.youtube_data.goes.videos')}</li>
              <li>{t('settings.youtube_data.goes.marks')}</li>
              <li>{t('settings.youtube_data.goes.channels')}</li>
            </ul>
          </div>
          <div>
            <h3 className="font-semibold">{t('settings.youtube_data.stays')}</h3>
            <ul className="mt-1.5 grid list-disc gap-1 pl-5">
              <li>{t('settings.youtube_data.stays.projects')}</li>
              <li>{t('settings.youtube_data.stays.topics')}</li>
              <li>{t('settings.youtube_data.stays.settings')}</li>
            </ul>
          </div>
          <ErrorNote error={remove.error} />
        </Dialog>
      )}
    </Group>
  )
}

export function Discover() {
  const { t } = useI18n()
  const { settings, save, error } = useSave()
  const { discover, general } = settings
  const regions = useRegionOptions(discover.region)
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
                onChange={(event) => {
                  forgetFeed()
                  save({ discover: { region: event.target.value } })
                }}
              >
                {regions.map(({ value, label }) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <IntervalField
            value={discover.interval_hours}
            error={error}
            onChange={(interval_hours) => save({ discover: { interval_hours } })}
          />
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
      <Group title={t('settings.background')}>
        <Toggle
          label={t('settings.background.toggle')}
          help={t('settings.background.help')}
          checked={general.run_in_background}
          onChange={(run_in_background) => save({ general: { run_in_background } })}
        />
      </Group>
      <DeleteFeedData />
    </>
  )
}
