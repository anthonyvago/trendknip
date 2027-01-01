import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import type { Clip } from '../../api/clips'
import { useCreationOf } from '../../api/voices'
import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { CostQuestion } from '../create/CostQuestion'
import { isBeingMade, progressOf } from '../create/progress'
import { Section } from '../editor/Section'
import { UndoVoice, VoiceChange } from './VoiceChange'

/** In the editor, for a video that the app made from a prompt: who tells the story. */
export function MadeVoiceSection({ jobId, clip }: { jobId: string; clip: Clip }) {
  const { t } = useI18n()
  const queries = useQueryClient()
  const [choosing, setChoosing] = useState(false)
  const creation = useCreationOf(jobId).data
  const video = creation?.videos.find(({ clip_id }) => clip_id === clip.id)

  // Once it is spoken again, the clip is another part of the file, with other words.
  const start = video?.preview?.start_s
  const before = useRef(start)
  useEffect(() => {
    const earlier = before.current
    before.current = start
    if (start === undefined || earlier === undefined || earlier === start) return
    void queries.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] !== 'create' })
  }, [start, queries])

  if (!creation || !video) return null
  const asks = creation.status === 'asks'
  const working = !asks && isBeingMade(video)
  return (
    <Section
      name="made-voice"
      title={t('voices.section')}
      summary={video.voice ? video.voice.name || t('voices.system') : t('voices.own')}
    >
      <p className="text-sm text-muted">
        {video.voice ? t('voices.now', { name: video.voice.name || t('voices.system') }) : t('voices.now.own')}
      </p>
      {asks && creation.cost && <CostQuestion creationId={creation.id} cost={creation.cost} />}
      {working && (
        <div role="status" className="grid gap-1.5 text-sm">
          <p>{t('voices.working')}</p>
          <ProgressBar value={progressOf(video)} label={t('voices.working')} />
        </div>
      )}
      {video.status === 'failed' && <ErrorNote error={video.error_code ?? 'internal'} />}
      {!asks && !working && (
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => setChoosing(true)}>{t('voices.change')}</Button>
          <UndoVoice creation={creation} video={video} />
        </div>
      )}
      {choosing && (
        <VoiceChange creation={creation} video={video} onClose={() => setChoosing(false)} />
      )}
    </Section>
  )
}
