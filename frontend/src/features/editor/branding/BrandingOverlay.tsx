import { useMemo, useSyncExternalStore } from 'react'

import { useLogo } from '../../../api/branding'
import type { CaptionStyle, Clip } from '../../../api/clips'
import { useSettings } from '../../../api/settings'
import { CaptionOverlay } from '../captions/CaptionOverlay'
import { fontsVersion, measureText, watchFonts } from '../captions/fonts'
import { captionsArea, type Box, type Frame, type TimedWord } from '../captions/layout'
import {
  placeLogo,
  placeTitle,
  TITLE_START_S,
  titleStyle,
  type LogoLook,
} from './layout'

export interface Branding {
  logo: { url: string; look: LogoLook; opacity: number } | null
  /** Empty without a title. */
  title: string
  /** Only during the first seconds of the clip. */
  titleAtStart: boolean
}

/** What belongs over a clip, from its own choices and the settings. */
export function useBranding(clip: Pick<Clip, 'logo' | 'title_card' | 'title'>): Branding {
  const settings = useSettings().data?.branding
  const picture = useLogo().data
  const { logo: wanted, title } = clip
  const { show, text } = clip.title_card
  return useMemo(
    () => ({
      logo:
        settings && picture && (wanted ?? settings.logo_default)
          ? {
              url: picture.url,
              opacity: settings.logo_opacity,
              look: {
                width: picture.width,
                height: picture.height,
                size: settings.logo_size,
                margin: settings.logo_margin,
                corner: settings.logo_corner,
              },
            }
          : null,
      title: show === 'never' ? '' : text || title,
      titleAtStart: show === 'start',
    }),
    [settings, picture, wanted, show, text, title],
  )
}

/** The logo and the title, drawn in the pixels of the exported frame. */
export function BrandingOverlay({
  branding,
  time,
  words,
  style,
  position,
  frame,
  className,
}: {
  branding: Branding
  /** Seconds since the start of the clip. */
  time: number
  /** The words of the captions, which nothing here may cover. */
  words: readonly TimedWord[]
  style: CaptionStyle
  position: number | null
  frame: Frame
  className?: string
}) {
  const fonts = useSyncExternalStore(watchFonts, fontsVersion)
  const { logo, title, titleAtStart } = branding
  const { box, card } = useMemo(() => {
    void fonts // Every width measured before a font arrived was wrong.
    if (!logo && !title) return { box: null, card: null }
    const area = captionsArea(words, style, position, frame, measureText)
    const box = logo && placeLogo(logo.look, frame, area)
    return { box, card: placeTitle(title, style, frame, area, box, measureText) }
  }, [fonts, logo, title, words, style, position, frame])

  return (
    <>
      {logo && box && <LogoPicture url={logo.url} opacity={logo.opacity} box={box} frame={frame} className={className} />}
      {card && (!titleAtStart || time < TITLE_START_S) && (
        <CaptionOverlay
          caption={{
            group: card.words.map((text, index) => ({ index, text, start: 0, end: 0 })),
            active: -1,
          }}
          time={0}
          style={titleStyle(style, card.size)}
          position={card.position}
          frame={frame}
          className={className}
        />
      )}
    </>
  )
}

function LogoPicture({
  url,
  opacity,
  box,
  frame,
  className,
}: {
  url: string
  opacity: number
  box: Box
  frame: Frame
  className?: string
}) {
  return (
    <svg viewBox={`0 0 ${frame.width} ${frame.height}`} className={className} aria-hidden="true">
      <image {...box} href={url} opacity={opacity} preserveAspectRatio="none" data-logo="" />
    </svg>
  )
}
