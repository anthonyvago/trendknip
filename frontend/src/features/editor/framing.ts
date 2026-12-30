/** Which part of the source is visible, the same way the export cuts it out. */
import type { Clip, CropPath, CropSegment, Framing, PlacedCropPath, Ratio } from '../../api/clips'
import type { Frame } from './captions/layout'

export const RATIOS: Record<Ratio, Frame> = {
  '9:16': { width: 1080, height: 1920 },
  '1:1': { width: 1080, height: 1080 },
  '16:9': { width: 1920, height: 1080 },
}

/** The visible part as fractions of the source, so any copy of the video will do. */
export interface View {
  x: number
  y: number
  width: number
  height: number
}

/** `null` shows the whole picture on a blurred background. */
export type Crop = View | null

const even = (value: number) => Math.max(2, value - (value % 2))

function cropSize(source: Frame, ratio: Ratio): Frame {
  const target = RATIOS[ratio].width / RATIOS[ratio].height
  const wider = source.width / source.height > target
  return {
    width: even(wider ? Math.round(source.height * target) : source.width),
    height: even(wider ? source.height : Math.round(source.width / target)),
  }
}

/** How far the frame can move, as fractions of the source. */
export function roomToMove(source: Frame, ratio: Ratio) {
  const size = cropSize(source, ratio)
  return { x: 1 - size.width / source.width, y: 1 - size.height / source.height }
}

function placed(source: Frame, ratio: Ratio, { x, y }: { x: number; y: number }): View {
  const room = roomToMove(source, ratio)
  return { x: x * room.x, y: y * room.y, width: 1 - room.x, height: 1 - room.y }
}

/** Position between two keyframes. Never looks past the segment, so a cut stays a cut. */
function positionAt({ keyframes }: CropSegment, time: number) {
  const next = keyframes.findIndex((keyframe) => keyframe.t > time)
  if (next === 0 || keyframes.length === 1) return keyframes[0]!
  if (next < 0) return keyframes.at(-1) ?? { x: 0, y: 0 }
  const [a, b] = [keyframes[next - 1]!, keyframes[next]!]
  const part = (time - a.t) / (b.t - a.t)
  return { x: a.x + (b.x - a.x) * part, y: a.y + (b.y - a.y) * part }
}

function pathAt({ source_width, source_height, segments }: CropPath, time: number): Crop {
  const segment = segments.find(({ end_s }) => time < end_s) ?? segments.at(-1)
  if (!segment || segment.fit) return null
  const { x, y } = positionAt(segment, time)
  return {
    x: x / source_width,
    y: y / source_height,
    width: segment.width / source_width,
    height: segment.height / source_height,
  }
}

/** What to show at `time` in the source. Without a path yet, `auto` shows the centre. */
export function cropAt(
  { framing, ratio }: Pick<Clip, 'framing' | 'ratio'>,
  source: Frame,
  automatic: PlacedCropPath | undefined,
  time: number,
): Crop {
  if (framing.mode === 'fit') return null
  if (framing.mode === 'manual') return placed(source, ratio, framing)
  if (framing.mode === 'auto' && automatic?.path.segments.length) {
    return pathAt(automatic.path, time - automatic.startS)
  }
  return placed(source, ratio, { x: 0.5, y: 0.5 })
}

/** Start choosing from what is on screen, so the picture does not jump. */
export function manualFrom(crop: Crop, source: Frame, ratio: Ratio): Framing {
  const room = roomToMove(source, ratio)
  return {
    mode: 'manual',
    x: crop && room.x > 0 ? clamp(crop.x / room.x) : 0.5,
    y: crop && room.y > 0 ? clamp(crop.y / room.y) : 0.5,
  }
}

const clamp = (value: number) => Math.min(1, Math.max(0, value))

/**
 * Move the frame. `dx` and `dy` are fractions of the visible part; the picture
 * follows the pointer, so the frame goes the other way.
 */
export function dragFraming(
  framing: Framing,
  source: Frame,
  ratio: Ratio,
  dx: number,
  dy: number,
): Framing {
  const room = roomToMove(source, ratio)
  const move = (value: number, delta: number, space: number) =>
    space > 0 ? clamp(value - (delta * (1 - space)) / space) : value
  return { mode: 'manual', x: move(framing.x, dx, room.x), y: move(framing.y, dy, room.y) }
}
