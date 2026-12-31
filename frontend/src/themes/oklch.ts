/**
 * OKLCH describes a colour by lightness, chroma, and hue, in steps that look even
 * to the eye. Formulas: Björn Ottosson, "A perceptual color space for image
 * processing" (https://bottosson.github.io/posts/oklab/).
 */
export interface Oklch {
  /** Lightness, 0 to 1. */
  l: number
  /** Chroma: 0 is grey, sRGB reaches about 0.32. */
  c: number
  /** Hue in radians. */
  h: number
}

const toLinear = (value: number) =>
  value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4

const fromLinear = (value: number) =>
  value <= 0.0031308 ? 12.92 * value : 1.055 * value ** (1 / 2.4) - 0.055

/** The channels of `#RRGGBB` as linear light, 0 to 1. */
export function linearRgb(hex: string): [number, number, number] {
  const value = Number.parseInt(hex.slice(1), 16)
  return [
    toLinear(((value >> 16) & 255) / 255),
    toLinear(((value >> 8) & 255) / 255),
    toLinear((value & 255) / 255),
  ]
}

export function hexToOklch(hex: string): Oklch {
  const [r, g, b] = linearRgb(hex)
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
  const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s
  const bb = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s
  return {
    l: 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    c: Math.hypot(a, bb),
    h: Math.atan2(bb, a),
  }
}

function toLinearRgb({ l: lightness, c, h }: Oklch): [number, number, number] {
  const a = c * Math.cos(h)
  const b = c * Math.sin(h)
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ]
}

const fits = (color: Oklch) =>
  toLinearRgb(color).every((channel) => channel >= -0.0001 && channel <= 1.0001)

/** To `#RRGGBB`. A colour no screen can show gets less chroma, never another hue. */
export function oklchToHex(color: Oklch): string {
  let { c } = color
  if (!fits(color)) {
    let low = 0
    for (let step = 0; step < 16; step++) {
      const middle = (low + c) / 2
      if (fits({ ...color, c: middle })) low = middle
      else c = middle
    }
    c = low
  }
  const channels = toLinearRgb({ ...color, c }).map((channel) =>
    Math.round(fromLinear(Math.min(1, Math.max(0, channel))) * 255),
  )
  return `#${channels.map((value) => value.toString(16).padStart(2, '0')).join('')}`.toUpperCase()
}
