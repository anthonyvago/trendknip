import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { mediaUrl } from '../../api/client'
import { useCreateClip, useJobMedia, useJobWords, type TranscriptWord } from '../../api/clips'
import type { Job } from '../../api/projects'
import { formatDuration } from '../../app/format'
import { Button, Dialog, ErrorNote, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { find, mark } from './ownRange'
import { Playback } from './playback'
import { Transcript } from './Transcript'
import { Transport } from './Transport'
import type { Range } from './words'

const NO_WORDS: TranscriptWord[] = []
const NOTHING: Range = { start_word: Infinity, end_word: -1 }
/** YouTube does not count longer videos as Shorts. */
const LONGEST_SHORT_S = 180

/** Mark a start and an end in the whole transcript and make a clip of that part. */
export function OwnClip({ job, onClose }: { job: Job; onClose: () => void }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const loaded = useJobWords(job.id)
  const words = loaded.data ?? NO_WORDS
  const media = useJobMedia(job.id, job.source?.file_state === 'present')
  const create = useCreateClip(job.id)
  const [playback] = useState(() => new Playback())
  const [range, setRange] = useState<Range | null>(null)
  const [query, setQuery] = useState('')
  const [found, setFound] = useState<{ position: number } | null>(null)
  const [missing, setMissing] = useState(false)

  const timeline = useMemo(
    () => ({
      start: range ? words[range.start_word]!.start : 0,
      end: range ? words[range.end_word]!.end : (words.at(-1)?.end ?? 0),
      cuts: [],
    }),
    [range, words],
  )
  useEffect(() => playback.setTimeline(timeline), [playback, timeline])
  const length = timeline.end - timeline.start
  const video = media.data?.video_url

  const search = () => {
    const position = find(words, query, found?.position ?? -1)
    setMissing(position === null)
    if (position !== null) setFound({ position })
  }
  const make = async () => {
    if (!range) return
    const clip = await create.mutateAsync(range).catch(() => null)
    if (!clip) return
    onClose()
    void navigate(`/projects/${job.id}?clip=${clip.id}`)
  }

  return (
    <Dialog
      wide
      title={t('editor.own')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('editor.own.cancel')}</Button>
          <Button
            variant="primary"
            disabled={!range}
            busy={create.isPending}
            onClick={() => void make()}
          >
            {t('editor.own.make')}
          </Button>
        </>
      }
    >
      <p className="text-sm text-muted">{t('editor.own.help')}</p>
      <ErrorNote error={loaded.error ?? create.error} />
      <div className="mt-3 grid grid-cols-[minmax(0,1fr)_16rem] gap-4 max-[44rem]:grid-cols-1">
        <div className="flex h-[46vh] min-h-56 flex-col rounded-tk border border-line">
          <form
            role="search"
            className="flex gap-2 p-2"
            onSubmit={(event) => {
              event.preventDefault()
              search()
            }}
          >
            <TextInput
              aria-label={t('editor.own.search')}
              placeholder={t('editor.own.search')}
              value={query}
              onChange={({ target }) => {
                setQuery(target.value)
                setMissing(false)
              }}
            />
            <Button type="submit" disabled={!query.trim()}>
              {t('editor.own.next')}
            </Button>
          </form>
          <p role="status" className="px-3 text-xs text-muted">
            {missing && t('editor.own.not_found')}
          </p>
          <Transcript
            playback={playback}
            words={words}
            range={range ?? NOTHING}
            edits={NO_EDITS}
            goTo={found}
            free
            onEdge={(edge, index) => setRange(mark(words, range, edge, index))}
          />
        </div>
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-3">
          {video && (
            <video
              ref={playback.attach}
              src={mediaUrl(video)}
              className="aspect-video w-full rounded-tk bg-bg object-contain"
              aria-label={t('editor.own.preview')}
              playsInline
            />
          )}
          {video && <Transport playback={playback} timeline={timeline} />}
          <div role="status" className="grid gap-1 text-sm">
            <p>
              {range
                ? t('editor.own.length', { length: formatDuration(length) })
                : t('editor.own.nothing')}
            </p>
            {range && length > LONGEST_SHORT_S && (
              <p className="text-xs text-muted">{t('editor.own.long')}</p>
            )}
          </div>
          {range && video && (
            <Button
              className="justify-self-start"
              onClick={() => playback.playPart(timeline.start, timeline.end)}
            >
              {t('editor.own.play')}
            </Button>
          )}
        </div>
      </div>
    </Dialog>
  )
}

const NO_EDITS = {}
