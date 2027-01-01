import { useState } from 'react'

import type { Creation, CreationVideo } from '../../api/create'
import { firstSentence, useSpeak, type Voice } from '../../api/voices'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AiNotice, noticeFor } from '../settings/AiNotice'
import { VoiceDialog } from './VoiceDialog'
import { VoicePicker } from './VoicePicker'

/**
 * Another voice for a video that is there already. Closes once the work has begun: the
 * screen below shows how far it is.
 */
export function VoiceChange({
  creation,
  video,
  onClose,
}: {
  creation: Creation
  video: CreationVideo
  onClose: () => void
}) {
  const { t } = useI18n()
  const { speak } = useSpeak(creation.id, video.id)
  const [chosen, setChosen] = useState<Voice | null>(null)
  const [all, setAll] = useState(false)
  const { voice: now } = video
  const { voice: wish } = creation.options
  const speed = wish.kind === 'computer' ? wish.speed : 1

  const notice = noticeFor(speak.error)
  const use = () => {
    if (chosen) speak.mutate({ voice: { id: chosen.id, speed }, all }, { onSuccess: onClose })
  }

  return (
    <VoiceDialog
      title={t('voices.choose')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button
            variant="primary"
            disabled={!chosen || (chosen.id === now?.id && !all)}
            busy={speak.isPending}
            onClick={use}
          >
            {t('voices.use')}
          </Button>
        </>
      }
    >
      <p className="text-muted">
        {now ? t('voices.now', { name: now.name || t('voices.system') }) : t('voices.now.own')}
      </p>
      <VoicePicker
        language={creation.plan.language}
        value={chosen?.id ?? now?.id ?? null}
        onChange={setChosen}
        ownSentence={(voice) => firstSentence(creation.id, video.id, voice.id)}
      />
      {creation.videos.length > 1 && (
        <label className="flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={all}
            onChange={(event) => setAll(event.target.checked)}
            className="size-4 accent-accent"
          />
          {t('voices.all', { count: creation.videos.length })}
        </label>
      )}
      {notice ? (
        <AiNotice
          provider={notice}
          about="prompt"
          onAccepted={use}
          onCancel={() => speak.reset()}
        />
      ) : (
        <ErrorNote error={speak.error} />
      )}
    </VoiceDialog>
  )
}

/** Back to the voice before, and then to this one again. Costs nothing. */
export function UndoVoice({ creation, video }: { creation: Creation; video: CreationVideo }) {
  const { t } = useI18n()
  const { undo } = useSpeak(creation.id, video.id)
  if (!video.can_undo_voice) return null
  return (
    <>
      <Button busy={undo.isPending} onClick={() => undo.mutate()}>
        {t('voices.undo')}
      </Button>
      <ErrorNote error={undo.error} />
    </>
  )
}
