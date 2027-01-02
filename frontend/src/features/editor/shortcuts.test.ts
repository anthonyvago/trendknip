import { afterEach, describe, expect, it } from 'vitest'

import { shortcutFor, type Shortcut } from './shortcuts'

function press(html: string, key: string, modifiers: KeyboardEventInit = {}): Shortcut | null {
  document.body.innerHTML = html
  let result: Shortcut | null = null
  const listen = (event: KeyboardEvent) => void (result = shortcutFor(event))
  window.addEventListener('keydown', listen, { once: true })
  const target = document.body.querySelector('[data-target]') ?? document.body
  target.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, ...modifiers }))
  return result
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('shortcuts', () => {
  it('knows the keys', () => {
    expect(press('', ' ')).toBe('play')
    expect(press('', 'A')).toBe('approve')
    expect(press('', 'ArrowDown')).toBe('nextClip')
    expect(press('', 's')).toBe('toggleSelection')
    expect(press('', 'z', { ctrlKey: true })).toBe('undo')
    expect(press('', 'Z', { metaKey: true, shiftKey: true })).toBe('redo')
    expect(press('', 'a', { ctrlKey: true })).toBe('selectAll')
    expect(press('', 'ArrowDown', { shiftKey: true })).toBe('selectDown')
    expect(press('', 'x', { ctrlKey: true })).toBeNull()
  })

  it('never fires while typing or in a dialog', () => {
    for (const field of ['<input data-target>', '<textarea data-target></textarea>']) {
      expect(press(field, 'a')).toBeNull()
      expect(press(field, 'z', { ctrlKey: true })).toBeNull()
    }
    expect(press('<dialog open><button data-target></button></dialog>', 'a')).toBeNull()
  })

  it('leaves the arrow keys to controls that use them', () => {
    expect(press('<input type="range" data-target>', 'ArrowLeft')).toBeNull()
    expect(press('<div role="slider" data-target></div>', 'ArrowLeft')).toBeNull()
    expect(press('<div data-uses-arrows><button data-target></button></div>', 'ArrowUp')).toBeNull()
    expect(press('<input type="range" data-target>', 'a')).toBe('approve')
  })
})
