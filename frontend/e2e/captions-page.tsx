import { createRoot } from 'react-dom/client'

import '../src/app/styles.css'
import { watchBackend } from '../src/api/bridge'
import { connect, request } from '../src/api/client'
import type { CaptionStyle } from '../src/api/clips'
import { BrandingOverlay, type Branding } from '../src/features/editor/branding/BrandingOverlay'
import { CaptionOverlay } from '../src/features/editor/captions/CaptionOverlay'
import { measureText } from '../src/features/editor/captions/fonts'
import {
  captionAt,
  groupWords,
  type Frame,
  type TimedWord,
} from '../src/features/editor/captions/layout'
import { clearStyle } from '../src/features/editor/safeArea'

export interface CaptionScene {
  style: CaptionStyle
  words: TimedWord[]
  time: number
  position: number | null
  frame: Frame
  branding?: Branding
  /** For captions that keep out of the areas that apps cover. */
  clear?: { faces: [number, number] | null; title: boolean }
}

/** Grey, so that a black outline or box shows as well. Also in caption_frame.py. */
const BACKGROUND = '#505050'

declare global {
  interface Window {
    captionStyles: () => Promise<CaptionStyle[]>
    showCaption: (scene: CaptionScene) => void
  }
}

const root = createRoot(document.getElementById('root')!)

watchBackend((status) => {
  if (status.state === 'ready') connect(status.baseUrl, status.token)
})

window.captionStyles = () => request('GET', '/api/caption-styles')

window.showCaption = ({ style: chosen, words, time, position, frame, branding, clear }) => {
  const style = clear ? clearStyle(chosen, words, frame, clear, measureText) : chosen
  const caption = captionAt(groupWords(words, style.words_per_line), time)
  root.render(
    <div style={{ width: frame.width, height: frame.height, background: BACKGROUND, position: 'relative' }}>
      {branding && (
        <BrandingOverlay
          branding={branding}
          time={time}
          words={words}
          style={style}
          position={position}
          frame={frame}
          className="absolute inset-0"
        />
      )}
      {caption && (
        <CaptionOverlay caption={caption} time={time} style={style} position={position} frame={frame} className="absolute inset-0" />
      )}
    </div>,
  )
}
