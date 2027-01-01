import { useState } from 'react'

import type { Creation, CreationVideo } from '../../api/create'
import { useSpeak, type Voice } from '../../api/voices'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useVoiceSets } from './settings'
import { DownloadNote, VoiceErrorNote } from './SetNote'
import { VoiceDialog } from './VoiceDialog'
import { StoryVoicePicker } from './VoicePicker'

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

  const { missingFor } = useVoiceSets(creation.plan.language)
  const missing = missingFor(chosen?.id)

  const use = () => {
    if (!chosen) return
    speak.mutate(
      { voice: { id: chosen.id, speed }, all, confirm_download: missing !== undefined },
      { onSuccess: onClose },
    )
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
      {!now && <p className="text-muted">{t('voices.now.own')}</p>}
      <StoryVoicePicker
        creationId={creation.id}
        videoId={video.id}
        language={creation.plan.language}
        value={chosen?.id ?? now?.id ?? null}
        onChange={setChosen}
        now={now?.id}
        recommended={video.recommended_voice}
        note={missing && <DownloadNote set={missing} />}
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
      <VoiceErrorNote error={speak.error} retry={use} />
    </VoiceDialog>
  )
}

/** Back to the voice before, and then to this one again. */
export function UndoVoice({ creation, video }: { creation: Creation; video: CreationVideo }) {
  const { t } = useI18n()
  const { undo } = useSpeak(creation.id, video.id)
  if (!video.can_undo_voice) return null
  return (
    <>
      <Button busy={undo.isPending} onClick={() => undo.mutate()}>
        {t('voices.undo')}
      </Button>
      <VoiceErrorNote error={undo.error} retry={() => undo.mutate()} />
    </>
  )
}
