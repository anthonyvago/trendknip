import {
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
} from 'react'

import type { CaptionStyle, Clip, Framing, PlacedCropPath } from '../../api/clips'
import { useI18n } from '../../i18n'
import { BrandingOverlay, useBranding } from './branding/BrandingOverlay'
import { TITLE_START_S } from './branding/layout'
import { CaptionOverlay } from './captions/CaptionOverlay'
import { captionAt, groupWords, type Frame, type TimedWord } from './captions/layout'
import { cropAt, dragFraming, RATIOS, roomToMove, type Crop } from './framing'
import { usePlayback, type Playback } from './playback'
import { isUpright, safeArea } from './safeArea'
import { toClip, type Timeline } from './clipTime'

/** Behind audio without a picture, the same as in the export. */
export const EMPTY_PICTURE = '#14161a'
/** The blurred background needs no detail. */
const BACKDROP_SCALE = 1 / 12
/** Moving less than this is a click. */
const DRAG_PX = 4
const KEY_STEP = 0.02

const ARROWS: Record<string, [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
}

/** The clip as it will be exported: the same part of the picture and the same captions. */
export function Player({
  playback,
  src,
  onBroken,
  source,
  hasVideo,
  clip,
  cropPath,
  timeline,
  words,
  style,
  guide,
  onFraming,
}: {
  playback: Playback
  src: string
  /** The video cannot be loaded, for example because its link has expired. */
  onBroken: () => void
  source: Frame
  hasVideo: boolean
  clip: Pick<Clip, 'framing' | 'ratio' | 'caption_position' | 'logo' | 'title_card' | 'title'>
  cropPath: PlacedCropPath | undefined
  timeline: Timeline
  /** In the time of the clip. */
  words: readonly TimedWord[]
  style: CaptionStyle | undefined
  /** Show which parts apps cover with their own buttons. */
  guide: boolean
  onFraming: (framing: Framing) => void
}) {
  const { t } = useI18n()
  const box = useRef<HTMLDivElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const backdrop = useRef<HTMLCanvasElement>(null)
  const { framing, ratio } = clip
  const frame = RATIOS[ratio]
  const room = roomToMove(source, ratio)
  const movable = hasVideo && framing.mode === 'manual' && (room.x > 0 || room.y > 0)

  useLayoutEffect(() => {
    playback.attach(video.current)
    return () => playback.attach(null)
  }, [playback])

  // Written straight to the elements: this runs for every frame of the video.
  useLayoutEffect(() => {
    const paint = () => {
      if (!video.current || !hasVideo) return
      const crop = cropAt({ framing, ratio }, source, cropPath, playback.time)
      showCrop(video.current, crop)
      if (backdrop.current) {
        backdrop.current.hidden = crop !== null
        if (!crop) drawBackdrop(backdrop.current, video.current)
      }
    }
    paint()
    const element = video.current
    element?.addEventListener('seeked', paint)
    element?.addEventListener('loadeddata', paint)
    const stop = playback.subscribe(paint)
    return () => {
      stop()
      element?.removeEventListener('seeked', paint)
      element?.removeEventListener('loadeddata', paint)
    }
  }, [playback, framing, ratio, source, cropPath, hasVideo])

  const move = (dx: number, dy: number, from = framing) =>
    onFraming(dragFraming(from, source, ratio, dx, dy))
  const drag = useDrag(box, framing, movable, move, playback.toggle)

  const onKeyDown = (event: KeyboardEvent) => {
    const arrow = ARROWS[event.key]
    if (!arrow || !movable) return
    event.preventDefault()
    const step = event.shiftKey ? KEY_STEP * 5 : KEY_STEP
    // The arrow moves the frame, a drag moves the picture under it.
    move(-arrow[0] * step, -arrow[1] * step)
  }

  return (
    <section
      aria-label={t('editor.preview')}
      className="grid h-full min-h-0 place-items-center [container-type:size]"
    >
      <div
        ref={box}
        className={`relative overflow-hidden rounded-tk outline-offset-4 select-none ${movable ? 'cursor-grab touch-none active:cursor-grabbing' : 'cursor-pointer'}`}
        style={{
          background: EMPTY_PICTURE,
          aspectRatio: `${frame.width} / ${frame.height}`,
          width: `min(100cqw, ${(100 * frame.width) / frame.height}cqh)`,
        }}
        {...(movable && {
          tabIndex: 0,
          role: 'group',
          'aria-label': t('editor.framing.move'),
          'data-uses-arrows': '',
        })}
        onKeyDown={onKeyDown}
        {...drag}
      >
        <canvas
          ref={backdrop}
          hidden
          className="absolute inset-0 size-full scale-110 blur-[2cqw]"
          width={frame.width * BACKDROP_SCALE}
          height={frame.height * BACKDROP_SCALE}
        />
        <video
          ref={video}
          src={src}
          playsInline
          preload="auto"
          className={`absolute top-0 left-0 max-w-none ${hasVideo ? '' : 'invisible'}`}
          onLoadedMetadata={() => playback.seek(playback.time)}
          onError={onBroken}
        />
        {style && (
          <LiveBranding
            playback={playback}
            clip={clip}
            timeline={timeline}
            words={words}
            style={style}
            frame={frame}
          />
        )}
        {style && (
          <LiveCaption
            playback={playback}
            timeline={timeline}
            words={words}
            style={style}
            position={clip.caption_position}
            frame={frame}
          />
        )}
        {guide && <CoveredAreas frame={frame} />}
      </div>
    </section>
  )
}

/** The parts of an upright clip where apps put their own buttons and texts. */
function CoveredAreas({ frame }: { frame: Frame }) {
  const { width, height } = frame
  const safe = safeArea(frame)
  if (!isUpright(frame)) return null
  const free = {
    x: safe.left * width,
    y: safe.top * height,
    width: (1 - safe.left - safe.right) * width,
    height: (1 - safe.top - safe.bottom) * height,
  }
  const { x, y } = free
  const inner = `M${x} ${y}h${free.width}v${free.height}h${-free.width}z`
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="pointer-events-none absolute inset-0 size-full"
      aria-hidden="true"
      data-guide=""
    >
      <path d={`M0 0h${width}v${height}h${-width}z${inner}`} fillRule="evenodd" fill="#000" fillOpacity={0.35} />
      <path d={inner} fill="none" stroke="#fff" strokeWidth={4} strokeDasharray="16 12" />
    </svg>
  )
}

function showCrop(video: HTMLVideoElement, crop: Crop) {
  Object.assign(
    video.style,
    crop
      ? {
          objectFit: 'fill',
          width: `${100 / crop.width}%`,
          height: `${100 / crop.height}%`,
          transform: `translate(${-crop.x * 100}%, ${-crop.y * 100}%)`,
        }
      : { objectFit: 'contain', width: '100%', height: '100%', transform: 'none' },
  )
}

/** The whole picture enlarged until it fills the frame. CSS blurs it. */
function drawBackdrop(canvas: HTMLCanvasElement, video: HTMLVideoElement) {
  if (!video.videoWidth) return
  const scale = Math.max(canvas.width / video.videoWidth, canvas.height / video.videoHeight)
  const width = video.videoWidth * scale
  const height = video.videoHeight * scale
  canvas
    .getContext('2d')
    ?.drawImage(video, (canvas.width - width) / 2, (canvas.height - height) / 2, width, height)
}

/** Dragging moves the picture, a click plays or pauses. */
function useDrag(
  box: React.RefObject<HTMLDivElement | null>,
  framing: Framing,
  movable: boolean,
  move: (dx: number, dy: number, from: Framing) => void,
  onClick: () => void,
) {
  const [start, setStart] = useState<{ x: number; y: number; framing: Framing } | null>(null)
  const moved = useRef(false)
  return {
    onPointerDown: (event: PointerEvent<HTMLDivElement>) => {
      moved.current = false
      if (!movable || event.button !== 0) return
      event.currentTarget.setPointerCapture(event.pointerId)
      setStart({ x: event.clientX, y: event.clientY, framing })
    },
    onPointerMove: (event: PointerEvent) => {
      if (!start || !box.current) return
      const { width, height } = box.current.getBoundingClientRect()
      const [dx, dy] = [event.clientX - start.x, event.clientY - start.y]
      moved.current ||= Math.hypot(dx, dy) > DRAG_PX
      if (moved.current) move(dx / width, dy / height, start.framing)
    },
    onPointerUp: () => setStart(null),
    onPointerCancel: () => setStart(null),
    onClick: () => {
      if (!moved.current) onClick()
    },
  }
}

function LiveBranding({
  playback,
  clip,
  timeline,
  words,
  style,
  frame,
}: {
  playback: Playback
  clip: Pick<Clip, 'caption_position' | 'logo' | 'title_card' | 'title'>
  timeline: Timeline
  words: readonly TimedWord[]
  style: CaptionStyle
  frame: Frame
}) {
  const branding = useBranding(clip)
  // Only drawn again when the title of the start appears or goes.
  usePlayback(playback, (state) => toClip(timeline, state.time) < TITLE_START_S)
  return (
    <BrandingOverlay
      branding={branding}
      time={toClip(timeline, playback.time)}
      words={words}
      style={style}
      position={clip.caption_position}
      frame={frame}
      className="pointer-events-none absolute inset-0 size-full"
    />
  )
}

function LiveCaption({
  playback,
  timeline,
  words,
  style,
  position,
  frame,
}: {
  playback: Playback
  timeline: Timeline
  words: readonly TimedWord[]
  style: CaptionStyle
  position: number | null
  frame: Frame
}) {
  const groups = useMemo(() => groupWords(words, style.words_per_line), [words, style])
  // Only the karaoke animation changes with every frame, the others per word.
  usePlayback(playback, (state) => {
    const time = toClip(timeline, state.time)
    const caption = captionAt(groups, time)
    if (!caption) return ''
    return style.animation === 'karaoke' ? time : `${caption.group[0]!.index} ${caption.active}`
  })
  const time = toClip(timeline, playback.time)
  const caption = captionAt(groups, time)
  if (!caption) return null
  return (
    <CaptionOverlay
      caption={caption}
      time={time}
      style={style}
      position={position}
      frame={frame}
      className="pointer-events-none absolute inset-0 size-full"
    />
  )
}
