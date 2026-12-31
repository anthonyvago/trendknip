import { useEffect, useState } from 'react'

import { Field } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { ChannelTopic } from '../ChannelTopic'
import { Group, NumberSetting } from '../fields'
import { useSave } from '../save'

const LIMITS = { shortest: 5, longest: 180, clips: 50, wishes: 1000 }

export function Clips() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const { clips } = settings
  const [wishes, setWishes] = useState(clips.extra_instructions)
  useEffect(() => setWishes(clips.extra_instructions), [clips.extra_instructions])

  return (
    <>
      <Group title={t('settings.clips.length')} intro={t('settings.clips.length.intro')}>
        <div className="grid items-start gap-5 sm:grid-cols-2">
          <NumberSetting
            label={t('settings.clips.shortest')}
            help={t('settings.clips.seconds')}
            value={clips.min_duration_s}
            min={LIMITS.shortest}
            max={clips.max_duration_s - 1}
            onSave={(min_duration_s) => save({ clips: { min_duration_s } })}
          />
          <NumberSetting
            label={t('settings.clips.longest')}
            help={t('settings.clips.seconds')}
            value={clips.max_duration_s}
            min={clips.min_duration_s + 1}
            max={LIMITS.longest}
            onSave={(max_duration_s) => save({ clips: { max_duration_s } })}
          />
        </div>
      </Group>
      <Group title={t('settings.clips.count')}>
        <NumberSetting
          label={t('settings.clips.count.label')}
          help={t('settings.clips.count.help')}
          value={clips.max_clips}
          min={1}
          max={LIMITS.clips}
          onSave={(max_clips) => save({ clips: { max_clips } })}
        />
      </Group>
      <Group title={t('settings.clips.wishes')}>
        <ChannelTopic />
        <Field label={t('settings.clips.wishes.label')} help={t('settings.clips.wishes.help')}>
          {(props) => (
            <textarea
              {...props}
              className="input min-h-24 resize-y"
              maxLength={LIMITS.wishes}
              placeholder={t('settings.clips.wishes.example')}
              value={wishes}
              onChange={(event) => setWishes(event.target.value)}
              onBlur={() => {
                if (wishes.trim() !== clips.extra_instructions) {
                  save({ clips: { extra_instructions: wishes.trim() } })
                }
              }}
            />
          )}
        </Field>
      </Group>
    </>
  )
}
