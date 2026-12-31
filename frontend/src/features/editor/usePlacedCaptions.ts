import { useMemo, useSyncExternalStore } from 'react'

import type { CaptionStyle, Clip, PlacedCropPath } from '../../api/clips'
import { fontsVersion, measureText, watchFonts } from './captions/fonts'
import { captionsArea, type TimedWord } from './captions/layout'
import { RATIOS } from './framing'
import { clearStyle, isCovered } from './safeArea'

/** Where the captions of this clip stand in the export, and whether apps cover them. */
export function usePlacedCaptions(
  clip: Clip,
  style: CaptionStyle | undefined,
  words: readonly TimedWord[],
  cropPath: PlacedCropPath | undefined,
): { style: CaptionStyle | undefined; covered: boolean } {
  const fonts = useSyncExternalStore(watchFonts, fontsVersion)
  const { ratio, clear_captions, caption_position } = clip
  const { show, text } = clip.title_card
  const title = show !== 'never' && Boolean(text || clip.title)
  const faces = (clip.framing.mode === 'auto' && cropPath?.path.faces) || null

  return useMemo(() => {
    void fonts // Every width measured before a font arrived was wrong.
    if (!style) return { style, covered: false }
    const frame = RATIOS[ratio]
    const placed = clear_captions
      ? clearStyle(style, words, frame, { faces, title }, measureText)
      : style
    const area = captionsArea(words, placed, caption_position, frame, measureText)
    return { style: placed, covered: area !== null && isCovered(area, frame) }
  }, [fonts, style, words, ratio, clear_captions, caption_position, faces, title])
}
