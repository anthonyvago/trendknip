import type { MessageKey, Params } from '../../i18n'

/** Why a value cannot be saved, or null when it is fine. */
export type Problem = { key: MessageKey; params?: Params } | null

export function checkNumber(text: string, min: number, max: number): Problem {
  const value = Number(text)
  const valid = text.trim() !== '' && Number.isInteger(value) && value >= min && value <= max
  return valid ? null : { key: 'settings.problem.number', params: { min, max } }
}

const OWN_NETWORK =
  /^(localhost|127(\.\d+){3}|10(\.\d+){3}|192\.168(\.\d+){2}|172\.(1[6-9]|2\d|3[01])(\.\d+){2}|\[::1\]|.+\.local)$/

export function isThisComputer(address: string): boolean {
  try {
    return /^(localhost|127(\.\d+){3}|\[::1\])$/.test(new URL(address).hostname)
  } catch {
    return false
  }
}

/** Whether an address is on this computer or in the user's own network, like in the backend. */
export function isOwnNetwork(address: string | null): boolean {
  try {
    return OWN_NETWORK.test(new URL(address ?? '').hostname)
  } catch {
    return false
  }
}

/** Keys travel to this address, so outside the own network it has to be https. */
export function checkAddress(text: string): Problem {
  let url: URL
  try {
    url = new URL(text)
  } catch {
    return { key: 'settings.problem.address' }
  }
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
    return { key: 'settings.problem.address' }
  }
  if (url.protocol === 'http:' && !isOwnNetwork(text)) {
    return { key: 'settings.problem.https' }
  }
  return null
}

export const PLACEHOLDERS = ['title', 'rank', 'ratio', 'date', 'project'] as const
export type Placeholder = (typeof PLACEHOLDERS)[number]

export function checkFilenamePattern(pattern: string): Problem {
  if (!pattern.trim()) return { key: 'settings.problem.required' }
  if (pattern.length > 200) return { key: 'settings.problem.too_long', params: { max: 200 } }
  const rest = pattern.replace(/\{(\w+)\}/g, (whole, name: string) =>
    (PLACEHOLDERS as readonly string[]).includes(name) ? '' : whole,
  )
  if (/[{}]/.test(rest)) return { key: 'settings.export.pattern.unknown' }
  // Windows refuses these in a file name.
  if (/[\\/:*?"<>|]/.test(rest)) return { key: 'settings.export.pattern.characters' }
  return null
}

export const exampleFilename = (pattern: string, values: Record<Placeholder, string>) =>
  `${pattern.replace(/\{(\w+)\}/g, (_, name: string) => values[name as Placeholder])}.mp4`
