import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { copyText } from './copy'

const clipboard = (value: unknown) =>
  Object.defineProperty(navigator, 'clipboard', { value, configurable: true })

let copied: string | null = null
beforeEach(() => {
  copied = null
  document.body.innerHTML = '<button>x</button>'
  document.querySelector('button')!.focus()
  document.execCommand = vi.fn(() => {
    copied = (document.activeElement as HTMLTextAreaElement).value
    return true
  })
})
afterEach(() => clipboard(undefined))

it('uses the clipboard of the browser', async () => {
  const writeText = vi.fn(() => Promise.resolve())
  clipboard({ writeText })
  expect(await copyText('tekst')).toBe(true)
  expect(writeText).toHaveBeenCalledWith('tekst')
  expect(copied).toBeNull()
})

it.each([
  ['is missing', undefined],
  ['refuses', { writeText: () => Promise.reject(new Error('NotAllowedError')) }],
])('still copies when it %s', async (_, value) => {
  clipboard(value)
  expect(await copyText('regel 1\nregel 2')).toBe(true)
  expect(copied).toBe('regel 1\nregel 2')
  expect(document.querySelector('textarea')).toBeNull()
  expect(document.activeElement?.tagName).toBe('BUTTON')
})

it('says so when nothing was copied', async () => {
  document.execCommand = () => false
  expect(await copyText('tekst')).toBe(false)
})
