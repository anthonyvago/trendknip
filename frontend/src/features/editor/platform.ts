import type { MessageKey } from '../../i18n'

const agent = navigator.userAgent
export const isMac = agent.includes('Mac')

export const revealLabel: MessageKey = isMac
  ? 'editor.reveal.mac'
  : agent.includes('Windows')
    ? 'editor.reveal.windows'
    : 'editor.reveal.other'
