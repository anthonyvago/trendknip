import { createRoot } from 'react-dom/client'

import '../src/app/styles.css'
import { watchBackend } from '../src/api/bridge'
import { connect, request } from '../src/api/client'
import type { CaptionStyle } from '../src/api/clips'
import { CaptionOverlay } from '../src/features/editor/captions/CaptionOverlay'
import {
  captionAt,
  groupWords,
  type Frame,
  type TimedWord,
} from '../src/features/editor/captions/layout'

export interface CaptionScene {
  style: CaptionStyle
  words: TimedWord[]
  time: number
  position: number | null
  frame: Frame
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

window.showCaption = ({ style, words, time, position, frame }) => {
  const caption = captionAt(groupWords(words, style.words_per_line), time)
  root.render(
    <div style={{ width: frame.width, height: frame.height, background: BACKGROUND }}>
      {caption && (
        <CaptionOverlay caption={caption} time={time} style={style} position={position} frame={frame} />
      )}
    </div>,
  )
}
