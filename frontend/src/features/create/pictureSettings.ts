import type { ComponentType } from 'react'

import { AiImageKeys } from './AiImageKeys'
import { AiVideoKey } from './AiVideoKey'
import { FootageLibrary } from './FootageLibrary'
import { PexelsKey, PixabayKey } from './StockKey'

export interface PictureSettingsProps {
  /** The user has just filled in what the source needs, so they want to use it. */
  onReady: () => void
}

/** Settings of a source of pictures, by its id: a key, or a library of own footage. */
export const PICTURE_SETTINGS: Record<string, ComponentType<PictureSettingsProps>> = {
  own: FootageLibrary,
  pexels: PexelsKey,
  pixabay: PixabayKey,
  ai_image: AiImageKeys,
  ai_video: AiVideoKey,
}
