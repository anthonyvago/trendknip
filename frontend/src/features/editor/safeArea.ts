/**
 * Where the apps put their own buttons and texts, and where captions keep out of them, by
 * the same rules as `pipeline/safe_area.py` in the export. The one place for these areas in
 * the interface. `backend/tests/data/safe_area.json` holds both to the same answers.
 */
import type { CaptionStyle, CropPath } from '../../api/clips'
import {
  captionsArea,
  type Box,
  type Frame,
  type Measure,
  type TimedWord,
} from './captions/layout'

/** Shorts, Reels, and TikTok over an upright video, as fractions of the frame. */
const UPRIGHT = { top: 0.15, bottom: 0.35, left: 0.06, right: 0.18 }
const PLAIN = { top: 0, bottom: 0, left: 0, right: 0 }

const GAP = 0.01
const SIDE_GAP = 0.02
/** Captions may touch this much of the height of a face: the lowest part of the chin. */
const CHIN = 0.1

/** The position of a caption just above the covered area at the bottom. */
export const CLEAR_POSITION = UPRIGHT.bottom + GAP

export const isUpright = (frame: Frame) => frame.height > frame.width
export const safeArea = (frame: Frame) => (isUpright(frame) ? UPRIGHT : PLAIN)

/** The style with a place and a width that no button covers. An own style stays as it is. */
export function clearStyle(
  style: CaptionStyle,
  words: readonly TimedWord[],
  frame: Frame,
  { faces, title }: { faces: CropPath['faces']; title: boolean },
  measure: Measure,
): CaptionStyle {
  if (!style.builtin || !isUpright(frame)) return style
  const { width, height } = frame
  const clear = {
    ...style,
    position: CLEAR_POSITION,
    side_margin: ((UPRIGHT.right + SIDE_GAP) * width) / height,
  }
  // A title needs the place above the face.
  if (!faces || title) return clear
  const area = captionsArea(words, clear, null, frame, measure)
  if (!area) return clear
  const up = aboveFace(area.y / height, (area.y + area.height) / height, faces)
  return { ...clear, position: CLEAR_POSITION + up }
}

/** How far captions go up to leave the faces free. All are fractions from the top. */
export function aboveFace(top: number, bottom: number, faces: [number, number]): number {
  const [faceTop, faceBottom] = faces
  if (top >= faceBottom - CHIN * (faceBottom - faceTop) || bottom <= faceTop) return 0
  const up = bottom - (faceTop - GAP)
  return top - up >= UPRIGHT.top ? up : 0
}

/** Whether apps put their own texts over a part of the captions. */
export function isCovered(captions: Box, frame: Frame): boolean {
  const safe = safeArea(frame)
  return (
    isUpright(frame) &&
    (captions.y < safe.top * frame.height ||
      captions.y + captions.height > (1 - safe.bottom) * frame.height)
  )
}
