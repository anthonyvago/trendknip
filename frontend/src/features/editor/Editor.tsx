import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import {
  useCaptionStyles,
  useClipWords,
  useCropPath,
  useExportApproved,
  useFillers,
  useJobMedia,
  useJobWords,
  usePauses,
  type Clip,
  type ClipEdits,
} from '../../api/clips'
import { mediaUrl } from '../../api/client'
import { GENERATED } from '../../api/generate'
import { useRecordings, type Recording, type VoicePart } from '../../api/voice'
import type { Job } from '../../api/projects'
import { Loading } from '../../components/Loading'
import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { BrandingSettings } from './branding/BrandingSettings'
import { CaptionSettings } from './CaptionSettings'
import { Analyses } from '../projects/Analyses'
import { Credit } from '../projects/Credit'
import { BatchExport } from './BatchExport'
import { ClipActions } from './ClipActions'
import { filtered, LONG_LIST, neighbourOf, type ClipFilter } from './clipFilter'
import { ClipList } from './ClipList'
import { ContributionReminder } from './ContributionReminder'
import { lengthOf } from './clipTime'
import { nextNew, useGoOn } from './deciding'
import { DecisionNote, type Decision } from './DecisionNote'
import { saveStatus, withEdits, type EditState } from './edits'
import type { EditorStore } from './editorStore'
import { findEverywhere, type Correction } from './everywhere'
import { EverywhereNote } from './EverywhereNote'
import { cropAt, manualFrom } from './framing'
import { FramingSettings } from './FramingSettings'
import { Icon } from './icons'
import { joinCuts, removedFillers, removedPauses, withoutFillers } from './pauses'
import { PauseSettings, usePauseNote } from './PauseSettings'
import { Playback } from './playback'
import { MissingVideo } from './MissingVideo'
import { NoMoment } from './NoMoment'
import { OpeningCheck } from './OpeningCheck'
import { OwnClip } from './OwnClip'
import { Player } from './Player'
import { CLEAR_POSITION } from './safeArea'
import { ShortcutHelp } from './ShortcutHelp'
import { Timeline } from './Timeline'
import { TitleChoice } from './TitleChoice'
import { TitleField } from './TitleField'
import { Transcript } from './Transcript'
import { Transport } from './Transport'
import { useSelection } from './useSelection'
import { usePlacedCaptions } from './usePlacedCaptions'
import { useEditor, useReloadAfterExport, useShortcuts } from './useEditor'
import { VoiceLane } from './voice/VoiceLane'
import { MadeVoiceSection } from '../voices/MadeVoiceSection'
import { VoiceSettings } from './voice/VoiceSettings'
import { introLength, placeVoice, withVoice } from './voice/layout'
import { captionWords, moveEdge, timesOf, wordAt, type Range } from './words'

const SEEK_STEP_S = 1
const NO_WORDS: never[] = []
const NO_PAUSES: never[] = []
const NO_RECORDINGS: ReadonlyMap<string, Recording> = new Map()
const NO_FILLERS: never[] = []

export function Editor({ job }: { job: Job }) {
  const { t } = useI18n()
  const { store, state, clips, loaded } = useEditor(job.id)
  const [params, setParams] = useSearchParams()
  const [playback] = useState(() => new Playback())
  const [help, setHelp] = useState(false)
  const { goOn, setGoOn } = useGoOn()
  useReloadAfterExport(job.id)

  const clip = clips.find(({ id }) => id === params.get('clip')) ?? clips[0]
  const select = (id: string) => setParams({ clip: id }, { replace: true })
  const showChanged = (ids: string[] | null) => {
    if (ids && clip && !ids.includes(clip.id)) select(ids[0]!)
  }

  return (
    <div className="grid h-full grid-cols-[minmax(0,1fr)] grid-rows-[auto_minmax(0,1fr)]">
      <header className="flex h-12 items-center gap-1 border-b border-line px-4 text-sm">
        <Link to="/projects" className="shrink-0 text-muted hover:text-text">
          ← {t('nav.projects')}
        </Link>
        <h1
          title={job.source?.title}
          className="ml-3 min-w-0 flex-1 truncate font-display font-semibold"
        >
          {job.source?.title}
        </h1>
        <SaveNote state={state} />
        <button
          type="button"
          className="btn btn-quiet p-1.5!"
          aria-label={t('editor.shortcut.undo')}
          disabled={!state.past.length}
          onClick={() => showChanged(store.undo())}
        >
          <Icon name="undo" />
        </button>
        <button
          type="button"
          className="btn btn-quiet p-1.5!"
          aria-label={t('editor.shortcut.redo')}
          disabled={!state.future.length}
          onClick={() => showChanged(store.redo())}
        >
          <Icon name="redo" />
        </button>
        <Button variant="quiet" aria-label={t('editor.shortcuts')} onClick={() => setHelp(true)}>
          ?
        </Button>
      </header>
      {clip ? (
        <ClipEditor
          job={job}
          clip={clip}
          saved={state.clips.find(({ id }) => id === clip.id)!}
          clips={clips}
          store={store}
          state={state}
          playback={playback}
          onSelect={select}
          onChanged={showChanged}
          onHelp={() => setHelp(true)}
          goOn={goOn}
        />
      ) : (
        <div className="p-8">
          <ErrorNote error={loaded.error}>
            <Button onClick={() => void loaded.refetch()}>{t('projects.reload')}</Button>
          </ErrorNote>
          {loaded.isPending && <Loading text={t('editor.loading')} />}
          {loaded.data?.length === 0 && (
            <div className="mx-auto grid max-w-2xl gap-6">
              <NoMoment job={job} />
              <Analyses job={job} />
            </div>
          )}
        </div>
      )}
      {help && <ShortcutHelp goOn={goOn} onGoOn={setGoOn} onClose={() => setHelp(false)} />}
    </div>
  )
}

function SaveNote({ state }: { state: EditState }) {
  const { t } = useI18n()
  const status = saveStatus(state)
  return (
    <p role="status" className={`mr-2 text-xs ${status === 'failed' ? 'text-bad' : 'text-muted'}`}>
      {t(`editor.save.${status}`)}
    </p>
  )
}

function ClipEditor({
  job,
  clip,
  saved,
  clips,
  store,
  state,
  playback,
  onSelect,
  onChanged,
  onHelp,
  goOn,
}: {
  job: Job
  clip: Clip
  saved: Clip
  clips: Clip[]
  store: EditorStore
  state: EditState
  playback: Playback
  onSelect: (id: string) => void
  onChanged: (ids: string[] | null) => void
  onHelp: () => void
  /** Open the next new clip after a decision. */
  goOn: boolean
}) {
  const { t } = useI18n()
  const [own, setOwn] = useState(false)
  const styles = useCaptionStyles()
  const transcript = useClipWords(saved)
  const words = transcript.data ?? NO_WORDS
  const hasVideo = job.source?.has_video ?? true
  // Nothing is said in a video that the graphics card made from a text.
  const hasSpeech = job.provider !== GENERATED
  const automatic = hasVideo && clip.framing.mode === 'auto'
  const hasFile = job.source?.file_state === 'present'
  const cropPath = useCropPath(
    saved,
    saved.ratio,
    hasFile && automatic && saved.framing.mode === 'auto',
  )
  const media = usePlayableVideo(job.id, hasFile)

  const { start, end } = timesOf(clip, saved, words)
  const range = useMemo<Range>(
    () => ({ start_word: clip.start_word, end_word: clip.end_word }),
    [clip.start_word, clip.end_word],
  )
  const pauses = usePauses(job.id)
  const fillers = useFillers(job.id)
  const { pauses: strength, kept_pauses, cut_fillers, kept_fillers } = clip
  const fillersOf = useCallback(
    (within: Range) =>
      removedFillers(fillers.data ?? NO_FILLERS, within, { cut_fillers, kept_fillers }),
    [fillers.data, cut_fillers, kept_fillers],
  )
  const cutsIn = useCallback(
    (within: Range) =>
      joinCuts([
        ...removedPauses(pauses.data ?? NO_PAUSES, within, { pauses: strength, kept_pauses }),
        ...fillersOf(within),
      ]),
    [pauses.data, strength, kept_pauses, fillersOf],
  )
  const { parts } = clip.voice
  const intro = introLength(parts)
  const timeline = useMemo(
    () => ({ start, end, cuts: cutsIn(range), intro }),
    [start, end, cutsIn, range, intro],
  )
  const recordings = useRecordings(job.id)
  const known = recordings.data ?? NO_RECORDINGS
  const placed = useMemo(() => placeVoice(timeline, parts), [timeline, parts])
  const spoken = useMemo(
    () => {
      const word_edits = withoutFillers(clip.word_edits, fillersOf(range))
      return withVoice(captionWords(words, { ...range, word_edits }, timeline), placed, known)
    },
    [words, range, clip.word_edits, timeline, fillersOf, placed, known],
  )
  const source = useMemo(
    () => ({ width: job.source?.width || 1920, height: job.source?.height || 1080 }),
    [job.source?.width, job.source?.height],
  )

  const chosen = styles.data?.find(({ id }) => id === clip.caption_style)
  const captions = usePlacedCaptions(clip, chosen, spoken, cropPath.data)
  const [guide, setGuide] = useState(false)

  // One hint at a time. First what is wrong with this clip, then what is only said once.
  const pauseNote = usePauseNote()
  const tellsPauses =
    !pauseNote.seen &&
    clip.pauses === 'long' &&
    removedPauses(pauses.data ?? NO_PAUSES, range, clip).length > 0
  const hint = captions.covered ? 'covered' : tellsPauses ? 'pauses' : 'contribution'

  const edit = useCallback(
    (change: Partial<ClipEdits>, continuous?: boolean) => store.edit(clip.id, change, continuous),
    [store, clip.id],
  )
  const [correction, setCorrection] = useState<{ step: object; made: Correction } | null>(null)
  const setWordEdits = useCallback(
    (word_edits: Clip['word_edits'], made: Omit<Correction, 'clipId'>) => {
      edit({ word_edits })
      const step = store.getState().past.at(-1)
      if (step) setCorrection({ step, made: { ...made, clipId: clip.id } })
    },
    [edit, store, clip.id],
  )
  // Only right after the correction, so it never is about something the user forgot.
  const lastCorrection = correction?.step === state.past.at(-1) ? correction?.made : undefined
  const allWords = useJobWords(job.id, lastCorrection !== undefined).data
  const everywhere = useMemo(
    () => (lastCorrection && allWords ? findEverywhere(lastCorrection, allWords, clips) : null),
    [lastCorrection, allWords, clips],
  )
  const trim = useCallback((next: Range) => edit({ ...next }), [edit])
  const moveTo = useCallback(
    (edge: 'start' | 'end', word: number) => trim(moveEdge(range, edge, word)),
    [trim, range],
  )

  const setParts = (next: VoicePart[], continuous?: boolean) =>
    edit({ voice: { ...clip.voice, parts: next } }, continuous)

  const addVoice = (part: VoicePart, replaces: VoicePart | undefined) => {
    const state = store.getState()
    const now = withEdits(state, state.clips.find(({ id }) => id === clip.id) ?? saved).voice
    const others = now.parts.filter(
      (other) => other.recording !== replaces?.recording || other.place !== replaces.place,
    )
    edit({ voice: { ...now, parts: [...others, part] } })
  }

  useEffect(() => playback.setTimeline(timeline), [playback, timeline])
  useEffect(
    () => playback.setVoices(placed, new Map([...known].map(([id, { url }]) => [id, url]))),
    [playback, placed, known],
  )
  // Another clip starts at its beginning. A trim of the same clip leaves the position alone.
  useEffect(() => {
    playback.pause()
    playback.rewind()
  }, [playback, clip.id])

  const [filter, setFilter] = useState<ClipFilter>('all')
  const shown = filtered(clips, clips.length > LONG_LIST ? filter : 'all')
  const selection = useSelection(shown, clip.id, onSelect)
  const startBatch = useExportApproved()
  const exportApproved = async () => {
    // Export uses what is saved.
    if (await store.saveNow()) startBatch.mutate(job.id)
  }

  const [decision, setDecision] = useState<Decision | null>(null)
  const actions = useRef<HTMLDivElement>(null)
  const keepsFocus = useRef(false)
  const decided = (status: Decision['status']) => {
    const step = store.getState().past.at(-1)
    if (step) setDecision({ status, step })
    startBatch.reset()
  }
  const judge = (status: Decision['status']) => {
    const next = goOn && clip.status === 'candidate' ? nextNew(clips, clip.id) : null
    edit({ status })
    decided(status)
    if (!next) return
    keepsFocus.current = actions.current?.contains(document.activeElement) ?? false
    onSelect(next)
  }
  // The buttons are those of another clip then. The keyboard stays at the same place.
  useEffect(() => {
    if (keepsFocus.current) actions.current?.querySelector<HTMLElement>('.btn-primary')?.focus()
    keepsFocus.current = false
  }, [clip.id])
  /** The clips that are selected together, or else the one that is open. */
  const decide = (status: Decision['status']) => {
    if (!selection.ids.size) return judge(status)
    store.editAll([...selection.ids].map((clipId) => ({ clipId, edits: { status } })))
    decided(status)
    selection.clear()
  }
  const lastDecision = decision?.step === state.past.at(-1) ? decision : null

  const neighbour = (step: 1 | -1) => {
    const next = neighbourOf(clips, shown, clip.id, step)
    if (next) onSelect(next)
  }
  const trimHere = (edge: 'start' | 'end') => {
    const word =
      edge === 'start'
        ? words.find((candidate) => candidate.end > playback.time)
        : words[wordAt(words, playback.time)]
    if (word) trim(moveEdge(range, edge, word.index))
  }
  useShortcuts({
    play: playback.toggle,
    back: () => playback.step(-SEEK_STEP_S),
    forward: () => playback.step(SEEK_STEP_S),
    previousClip: () => neighbour(-1),
    nextClip: () => neighbour(1),
    setStart: () => trimHere('start'),
    setEnd: () => trimHere('end'),
    selectUp: () => selection.extendBy(-1),
    selectDown: () => selection.extendBy(1),
    toggleSelection: () => selection.toggle(clip.id),
    selectAll: selection.all,
    clearSelection: selection.clear,
    approve: () => decide('kept'),
    reject: () => decide('discarded'),
    undo: () => onChanged(store.undo()),
    redo: () => onChanged(store.redo()),
    help: onHelp,
  })

  const saveError = Object.values(state.errors)[0]
  // The list shows the length of the clip as it is now, also before it is saved.
  const listed = shown.map((other) =>
    other.id === clip.id ? { ...clip, duration_s: lengthOf(timeline) } : other,
  )

  return (
    <div className="grid min-h-0 grid-rows-[auto_minmax(0,1fr)] grid-cols-[12rem_minmax(0,1fr)_17.5rem] max-[44rem]:block max-[44rem]:overflow-y-auto xl:grid-cols-[15rem_minmax(0,1fr)_23rem]">
      <div className="col-span-full">
        {hint === 'contribution' && <ContributionReminder job={job} clip={clip} />}
      </div>
      <div className="flex min-h-0 flex-col overflow-y-auto border-r border-line max-[44rem]:border-r-0 max-[44rem]:border-b">
        <ClipList
          clips={listed}
          total={clips.length}
          filter={filter}
          onFilter={(next) => {
            // What is selected and out of sight would be approved unseen.
            selection.clear()
            setFilter(next)
          }}
          selectedId={clip.id}
          onSelect={onSelect}
          selection={selection}
          onDecide={decide}
        />
        {hasSpeech && (
          <div className="shrink-0 border-t border-line px-4 py-3">
            <Button className="btn-small" onClick={() => setOwn(true)}>
              {t('editor.own')}
            </Button>
            {own && <OwnClip job={job} onClose={() => setOwn(false)} />}
          </div>
        )}
        <BatchExport
          jobId={job.id}
          clips={clips}
          start={startBatch}
          onStart={() => void exportApproved()}
          canExport={hasFile}
          className="max-h-72 min-h-16 overflow-y-auto border-t border-line px-4 py-3"
        />
        {job.source && (
          <Credit
            source={job.source}
            className="max-h-40 shrink-0 overflow-y-auto border-t border-line px-4 py-3"
          />
        )}
        <Analyses
          job={job}
          className="max-h-44 shrink-0 overflow-y-auto border-t border-line px-4 py-3"
        />
      </div>

      <div className="flex min-h-0 min-w-0 flex-col gap-3 p-4">
        {saveError !== undefined && (
          <ErrorNote error={saveError}>
            <p className="w-full">{t('editor.save.failed.help')}</p>
            <Button onClick={() => void store.saveNow()}>{t('editor.save.retry')}</Button>
          </ErrorNote>
        )}
        <ErrorNote
          error={
            transcript.error ?? styles.error ?? pauses.error ?? fillers.error ?? recordings.error
          }
        >
          <Button
            onClick={() =>
              void Promise.all(
                [transcript, styles, pauses, fillers, recordings].map((query) => query.refetch()),
              )
            }
          >
            {t('projects.reload')}
          </Button>
        </ErrorNote>
        <TitleField
          key={clip.id}
          title={clip.title}
          onTitle={(title, continuous) => edit({ title }, continuous)}
        />
        <div className="relative min-h-0 flex-1 max-[44rem]:h-96 max-[44rem]:flex-none">
          {cropPath.isLoading && (
            <Loading
              text={t('editor.framing.busy')}
              className="absolute inset-x-0 top-2 z-10 mx-auto w-fit max-w-60 rounded-tk bg-bg/85 px-2.5 py-1 text-center text-xs"
            />
          )}
          {job.source && !hasFile ? (
            <MissingVideo source={job.source} />
          ) : media.video_url === null ? (
            <Preparing progress={media.progress} error={media.error} onRetry={media.retry} />
          ) : (
            <Player
              playback={playback}
              src={media.video_url}
              onBroken={media.reload}
              source={source}
              hasVideo={hasVideo}
              clip={clip}
              cropPath={cropPath.data}
              words={spoken}
              style={captions.style}
              guide={guide}
              onFraming={(framing) => edit({ framing }, true)}
            />
          )}
        </div>
        <Transport playback={playback} timeline={timeline} />
        <div className="px-3">
          <Timeline
            playback={playback}
            words={words}
            range={range}
            start={start}
            end={end}
            duration={job.source?.duration_s ?? end}
            cutsIn={cutsIn}
            intro={intro}
            lane={(from, span) => (
              <VoiceLane
                placed={placed}
                timeline={timeline}
                from={from}
                span={span}
                onMove={(part, at_s) =>
                  setParts(parts.map((other) => (other === part ? { ...part, at_s } : other)), true)
                }
              />
            )}
            onTrim={trim}
          />
        </div>
      </div>

      <div className="flex min-h-0 flex-col border-l border-line max-[44rem]:border-t max-[44rem]:border-l-0">
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
          {hasSpeech && (
            <>
              <Transcript
                key={clip.id}
                playback={playback}
                words={words}
                range={range}
                edits={clip.word_edits}
                onEdits={setWordEdits}
                onEdge={moveTo}
                note={
                  everywhere && (
                    <EverywhereNote found={everywhere} onAccept={() => store.editAll(everywhere.changes)} />
                  )
                }
              />
              <OpeningCheck
                clip={clip}
                isSaved={clip.start_word === saved.start_word}
                words={words}
                spoken={spoken}
                timeline={timeline}
                placed={placed}
                playback={playback}
                onStart={(word) => moveTo('start', word)}
                onEnd={(word) => moveTo('end', word)}
                onTitleCard={(title_card) => edit({ title_card })}
              />
            </>
          )}
          {job.provider === 'made' && <MadeVoiceSection jobId={job.id} clip={clip} />}
          <VoiceSettings
            key={`voice-${clip.id}`}
            jobId={job.id}
            clip={clip}
            timeline={timeline}
            placed={placed}
            recordings={known}
            playback={playback}
            onChange={(voice, continuous) => edit({ voice }, continuous)}
            onAdd={addVoice}
          />
          {hasSpeech && (
            <PauseSettings
              clip={clip}
              range={range}
              pauses={pauses.data ?? NO_PAUSES}
              fillers={fillers.data ?? NO_FILLERS}
              words={words}
              playback={playback}
              onChange={edit}
              onNoteClosed={hint === 'pauses' ? pauseNote.close : undefined}
            />
          )}
          <CaptionSettings
            styles={styles.data ?? []}
            styleId={clip.caption_style}
            position={clip.caption_position}
            placedAt={captions.style?.position}
            covered={captions.covered}
            guide={clip.ratio === '9:16' ? guide : null}
            onGuide={setGuide}
            onClear={() =>
              edit(
                chosen?.builtin
                  ? { clear_captions: true, caption_position: null }
                  : { caption_position: CLEAR_POSITION },
              )
            }
            onStyle={(caption_style) => edit({ caption_style })}
            onPosition={(caption_position) => edit({ caption_position }, true)}
          />
          <BrandingSettings
            clip={clip}
            onLogo={(logo) => edit({ logo })}
            onTitle={(title_card, continuous) => edit({ title_card }, continuous)}
          />
          {hasVideo && (
            <FramingSettings
              framing={clip.framing}
              ratio={clip.ratio}
              source={source}
              warning={cropPath.data?.path.warning ?? null}
              onFraming={(framing) => {
                const shown = cropAt(clip, source, cropPath.data, playback.time)
                edit({
                  framing:
                    framing.mode === 'manual' ? manualFrom(shown, source, clip.ratio) : framing,
                })
              }}
              onRatio={(ratio) => edit({ ratio })}
            />
          )}
          {hasSpeech && (
            <TitleChoice clip={clip} words={words} onTitle={(title) => edit({ title })} />
          )}
        </div>
        <div ref={actions} className="border-t border-line p-4">
          <DecisionNote
            decision={lastDecision}
            clips={clips}
            onUndo={() => onChanged(store.undo())}
            canExport={hasFile && startBatch.isIdle}
            onExport={() => void exportApproved()}
          />
          <ClipActions
            key={clip.id}
            clip={clip}
            onDecide={judge}
            saveFirst={store.saveNow}
            canExport={hasFile}
          />
        </div>
      </div>
    </div>
  )
}

/** The address of the video, asked again once when its link turns out to have expired. */
function usePlayableVideo(jobId: string, enabled: boolean) {
  const media = useJobMedia(jobId, enabled)
  const [failures, setFailures] = useState(0)
  const { refetch } = media
  const video = media.data?.video_url
  return {
    video_url: failures > 1 || !video ? null : mediaUrl(video),
    progress: media.data?.progress ?? null,
    error: media.error ?? (failures > 1 ? 'media_missing' : null),
    reload: () => {
      setFailures((count) => count + 1)
      void refetch()
    },
    retry: () => {
      setFailures(0)
      void refetch()
    },
  }
}

function Preparing({
  progress,
  error,
  onRetry,
}: {
  progress: number | null
  error: unknown
  onRetry: () => void
}) {
  const { t } = useI18n()
  return (
    <div className="mx-auto grid h-full max-w-xs content-center gap-3 text-center text-sm">
      {error ? (
        <ErrorNote error={error}>
          <Button onClick={onRetry}>{t('projects.retry')}</Button>
        </ErrorNote>
      ) : (
        <>
          <p className="text-muted">{t('editor.preparing')}</p>
          <ProgressBar value={progress} label={t('editor.preparing')} />
        </>
      )}
    </div>
  )
}
