import type { MessageKey, Params } from '../../i18n'

/** Why a value cannot be saved, or null when it is fine. */
export type Problem = { key: MessageKey; params?: Params } | null

export function checkNumber(text: string, min: number, max: number): Problem {
  const value = Number(text)
  const valid = text.trim() !== '' && Number.isInteger(value) && value >= min && value <= max
  return valid ? null : { key: 'settings.problem.number', params: { min, max } }
}

/** Names without a dot, names for home networks, and private addresses. */
const OWN_NETWORK = [
  /^[a-z0-9_-]+\.?$/,
  /\.(localhost|local|lan|internal|home\.arpa)\.?$/,
  /^(127|10)(\.\d+){3}$/,
  /^(192\.168|169\.254)(\.\d+){2}$/,
  /^172\.(1[6-9]|2\d|3[01])(\.\d+){2}$/,
  /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])(\.\d+){2}$/, // home VPNs such as Tailscale
  /^\[(::1|f[cd][0-9a-f]{2}:.*|fe[89ab][0-9a-f]:.*)\]$/,
]

export function isThisComputer(address: string): boolean {
  try {
    return /^(localhost|127(\.\d+){3}|\[::1\])$/.test(new URL(address).hostname)
  } catch {
    return false
  }
}

/** Whether an address is on this computer or in the user's own network, like addresses.py. */
export function isOwnNetwork(address: string | null): boolean {
  try {
    const { hostname } = new URL(address ?? '')
    return OWN_NETWORK.some((pattern) => pattern.test(hostname))
  } catch {
    return false
  }
}

export const OLLAMA_PORT = 11434
export const LOCAL_OLLAMA = `http://localhost:${OLLAMA_PORT}`

/** What somebody means with an address of Ollama such as `homeserver` or `192.168.1.20:11434`. */
export function completeOllamaAddress(text: string): string {
  const typed = text.trim().replace(/\/+$/, '')
  if (!typed) return ''
  const [, scheme, rest = ''] = /^(?:(\w+):\/\/)?(.*)$/.exec(typed) ?? []
  // On the internet only https is allowed.
  const http = `http://${rest}`
  const full = scheme ? typed : isOwnNetwork(http) ? http : `https://${rest}`
  const host = rest.split('/')[0]!
  const hasPort = /:\d+$/.test(host)
  if (!full.startsWith('http://') || hasPort) return full
  return full.replace(host, `${host}:${OLLAMA_PORT}`)
}

/** The same address with http, for an Ollama that has no https. */
export function withoutHttps(address: string): string {
  const url = new URL(address)
  return `http://${url.hostname}:${url.port || OLLAMA_PORT}`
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

/** The server of ComfyUI, like generate/address.py. Without `http://` is fine, and empty is off. */
export function checkOwnServer(text: string): Problem {
  if (!text) return null
  const address = text.includes('://') ? text : `http://${text}`
  const problem = checkAddress(address)
  if (problem?.key === 'settings.problem.address') return problem
  return isOwnNetwork(address) ? null : { key: 'settings.problem.own_network' }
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
