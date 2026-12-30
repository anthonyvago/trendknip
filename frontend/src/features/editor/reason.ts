import { hasMessage, type MessageKey, type Params } from '../../i18n'

const QUICK = 'quick:'

/** An AI service gives a sentence. The choice without AI gives codes, see docs/API.md. */
export function reasonText(reason: string, t: (key: MessageKey, params?: Params) => string) {
  if (!reason.startsWith(QUICK)) return reason
  return reason
    .slice(QUICK.length)
    .split(',')
    .map((code) => `editor.reason.${code.trim()}`)
    .filter(hasMessage)
    .map((key) => t(key))
    .join(' ')
}
