export type Shortcut =
  | 'play'
  | 'back'
  | 'forward'
  | 'previousClip'
  | 'nextClip'
  | 'selectUp'
  | 'selectDown'
  | 'toggleSelection'
  | 'selectAll'
  | 'clearSelection'
  | 'setStart'
  | 'setEnd'
  | 'approve'
  | 'reject'
  | 'undo'
  | 'redo'
  | 'help'

/** The keys shown in the help dialog, in that order. */
export const SHORTCUT_KEYS: Record<Shortcut, string> = {
  play: 'Space',
  back: '←',
  forward: '→',
  previousClip: '↑',
  nextClip: '↓',
  selectUp: 'Shift ↑',
  selectDown: 'Shift ↓',
  toggleSelection: 'S',
  selectAll: 'Ctrl A',
  clearSelection: 'Esc',
  setStart: 'I',
  setEnd: 'O',
  approve: 'A',
  reject: 'X',
  undo: 'Ctrl Z',
  redo: 'Shift Ctrl Z',
  help: '?',
}

const PLAIN: Record<string, Shortcut> = {
  ' ': 'play',
  ArrowLeft: 'back',
  ArrowRight: 'forward',
  ArrowUp: 'previousClip',
  ArrowDown: 'nextClip',
  i: 'setStart',
  o: 'setEnd',
  a: 'approve',
  s: 'toggleSelection',
  Escape: 'clearSelection',
  x: 'reject',
  '?': 'help',
}

const WITH_SHIFT: Record<string, Shortcut> = {
  ArrowUp: 'selectUp',
  ArrowDown: 'selectDown',
}

const TEXT_INPUTS = ['text', 'search', 'url', 'email', 'password', 'number', 'tel']

function isTyping(target: Element): boolean {
  if (target instanceof HTMLInputElement) return TEXT_INPUTS.includes(target.type)
  return target.closest('textarea, select, [contenteditable="true"]') !== null
}

/** Whether the focused control uses this key itself. */
function belongsToControl(target: Element, key: string): boolean {
  if (key.startsWith('Arrow')) {
    return target.closest('input:not([type="checkbox"]), [role="slider"], [data-uses-arrows]') !== null
  }
  // After a click a button keeps the focus, but the user is not aiming at it anymore.
  return key === ' ' && target.matches('button, a, input, summary') && target.matches(':focus-visible')
}

export function shortcutFor(event: KeyboardEvent): Shortcut | null {
  const target = event.target instanceof Element ? event.target : document.body
  if (event.defaultPrevented || isTyping(target) || document.querySelector('dialog[open]')) {
    return null
  }
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key
  if (event.ctrlKey || event.metaKey) {
    if (event.altKey) return null
    if (key === 'z') return event.shiftKey ? 'redo' : 'undo'
    if (key === 'a') return event.shiftKey ? null : 'selectAll'
    return key === 'y' && event.ctrlKey ? 'redo' : null
  }
  if (event.altKey || belongsToControl(target, key)) return null
  return (event.shiftKey && WITH_SHIFT[key]) || (PLAIN[key] ?? null)
}
