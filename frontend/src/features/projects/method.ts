import type { MessageKey, Params } from '../../i18n'

const NAMES: Record<string, string> = {
  anthropic: 'Anthropic',
  openai: 'OpenAI',
  gemini: 'Gemini',
  ollama: 'Ollama',
}

/** How the highlights are chosen, in words. */
export const methodName = (
  provider: string,
  t: (key: MessageKey, params?: Params) => string,
): string =>
  provider === 'quick'
    ? t('projects.method.quick')
    : t('projects.method.ai', { name: NAMES[provider] ?? provider })
