import type { CSSProperties } from 'react'

import type { CaptionStyle } from '../../../api/clips'
import type { Measure } from './layout'

type Font = CaptionStyle['font']

/** The export uses fixed fonts without kerning or optical sizes. */
export const captionFont = (font: Font, bold: boolean): CSSProperties => ({
  fontFamily: font,
  fontWeight: bold && font !== 'Anton' ? 700 : 400,
  fontKerning: 'none',
  fontOpticalSizing: 'none',
  whiteSpace: 'pre',
})

/*
 * Measures with the same kind of element that draws the captions. A canvas would be
 * simpler, but it cannot switch off optical sizes and not every WebView can switch
 * off its kerning.
 */
const MEASURE_PX = 100
let ruler: SVGTextElement | null = null

function getRuler(): SVGTextElement {
  if (ruler) return ruler
  const namespace = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(namespace, 'svg')
  svg.setAttribute('aria-hidden', 'true')
  svg.style.cssText = 'position:absolute;width:0;height:0;visibility:hidden'
  ruler = svg.appendChild(document.createElementNS(namespace, 'text'))
  document.body.append(svg)
  return ruler
}

const widths = new Map<string, number>()
const watchers = new Set<() => void>()
const requested = new Set<string>()
let version = 0

/** Changes when a font has arrived: every width measured before that was wrong. */
export const fontsVersion = () => version

export function watchFonts(onChange: () => void) {
  watchers.add(onChange)
  return () => void watchers.delete(onChange)
}

function load(font: string) {
  if (requested.has(font)) return
  requested.add(font)
  void document.fonts.load(font).then(() => {
    widths.clear()
    version += 1
    watchers.forEach((notify) => notify())
  })
}

export const measureText: Measure = (font, bold, text) => {
  const css = captionFont(font, bold)
  load(`${css.fontWeight} ${MEASURE_PX}px ${font}`)
  const key = `${font}|${css.fontWeight}|${text}`
  let width = widths.get(key)
  if (width === undefined) {
    const element = getRuler()
    Object.assign(element.style, { ...css, fontSize: `${MEASURE_PX}px` })
    element.textContent = text
    width = element.getComputedTextLength() / MEASURE_PX
    widths.set(key, width)
  }
  return width
}
