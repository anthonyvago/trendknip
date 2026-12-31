import { useI18n } from '../../i18n'
import { TextSetting } from './fields'
import { useSave } from './save'

/** Context for an AI that chooses moments. Optional. */
export function ChannelTopic() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  return (
    <TextSetting
      label={t('settings.clips.topic')}
      help={t('settings.clips.topic.help')}
      placeholder={t('settings.clips.topic.example')}
      maxLength={200}
      value={settings.clips.channel_topic}
      check={() => null}
      onSave={(channel_topic) => save({ clips: { channel_topic } })}
    />
  )
}
