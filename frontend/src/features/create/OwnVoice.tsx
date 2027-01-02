import { useState } from 'react'

import { pickFile } from '../../api/bridge'
import type { Story, useVideoActions } from '../../api/create'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { RecordingPanel } from '../editor/voice/RecordingPanel'

const SOUND = ['wav', 'mp3', 'm4a', 'mp4', 'mov', 'webm']

/** Shows the story to the user, who records it or chooses a file. */
export function OwnVoice({
  story,
  voice,
  onClose,
}: {
  story: Story
  voice: ReturnType<typeof useVideoActions>['voice']
  onClose: () => void
}) {
  const { t } = useI18n()
  const [recording, setRecording] = useState(false)
  const [problem, setProblem] = useState<unknown>(null)
  const script = story.scenes.map(({ text }) => text).join('\n\n')
  const send = (sound: string | Blob) => {
    setRecording(false)
    setProblem(null)
    voice.mutate(sound, { onSuccess: onClose })
  }
  const choose = async () => {
    const path = await pickFile([{ name: t('create.own_voice.files'), extensions: SOUND }])
    if (path) send(path)
  }
  return (
    <Dialog title={t('create.own_voice.title', { title: story.title })} onClose={onClose}>
      {recording ? (
        <RecordingPanel
          script={script}
          onStarted={() => setProblem(null)}
          onDone={send}
          onFailed={(reason) => {
            setRecording(false)
            setProblem(reason)
          }}
          onCancel={() => setRecording(false)}
        />
      ) : (
        <>
          <p className="max-h-72 overflow-y-auto leading-relaxed whitespace-pre-wrap">{script}</p>
          <ErrorNote error={problem ?? voice.error} />
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" busy={voice.isPending} onClick={() => setRecording(true)}>
              {t('create.own_voice.record')}
            </Button>
            <Button busy={voice.isPending} onClick={() => void choose()}>
              {t('create.own_voice.choose')}
            </Button>
          </div>
        </>
      )}
    </Dialog>
  )
}
