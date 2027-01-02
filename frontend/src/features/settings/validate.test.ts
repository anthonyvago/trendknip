import { describe, expect, it } from 'vitest'

import {
  checkAddress,
  checkFilenamePattern,
  checkNumber,
  completeOllamaAddress,
  checkOwnServer,
  exampleFilename,
  withoutHttps,
} from './validate'

describe('checkNumber', () => {
  it('accepts whole numbers within the limits', () => {
    expect(checkNumber('5', 5, 10)).toBeNull()
    expect(checkNumber('10', 5, 10)).toBeNull()
  })
  it.each(['', '4', '11', '7.5', 'x'])('refuses "%s"', (text) => {
    expect(checkNumber(text, 5, 10)).toEqual({
      key: 'settings.problem.number',
      params: { min: 5, max: 10 },
    })
  })
})

describe('checkOwnServer', () => {
  it.each(['', '192.168.1.20', 'gaming-pc:8188', 'http://10.0.0.5:8188', 'https://pc.lan'])(
    'accepts "%s"',
    (text) => expect(checkOwnServer(text)).toBeNull(),
  )
  it.each(['https://comfy.example.com', '8.8.8.8', 'comfy.example.com:8188'])(
    'refuses %s, which is not in the own network',
    (text) => expect(checkOwnServer(text)?.key).toBe('settings.problem.own_network'),
  )
  it.each(['http://', 'http://me:key@192.168.1.20', 'a b'])('does not understand %s', (text) =>
    expect(checkOwnServer(text)?.key).toBe('settings.problem.address'),
  )
})

describe('checkAddress', () => {
  it.each([
    'https://api.example.com/v1',
    'http://localhost:11434',
    'http://127.0.0.1:1234/v1',
    'http://192.168.1.20:4007/api',
    'http://nas.local/api',
    'http://nas:4007',
    'http://postiz.lan',
    'http://100.100.1.2:4007',
    'http://[fd00::1]:4007',
  ])('accepts %s', (address) => expect(checkAddress(address)).toBeNull())

  it.each(['api.example.com', 'ftp://example.com', 'javascript:alert(1)', 'https://me:key@example.com'])(
    'refuses %s',
    (address) => expect(checkAddress(address)?.key).toBe('settings.problem.address'),
  )

  it.each([
    'http://api.example.com',
    'http://10.evil.example',
    'http://localhost.evil.example',
    'http://nas.local.evil.example',
    'http://100.128.1.2',
    'http://[2002:808:808::1]',
  ])(
    'does not send a key unprotected to %s',
    (address) => expect(checkAddress(address)?.key).toBe('settings.problem.https'),
  )
})

describe('address of Ollama', () => {
  it.each([
    ['192.168.1.20:11434', 'http://192.168.1.20:11434'],
    ['homeserver:11434', 'http://homeserver:11434'],
    [' homeserver ', 'http://homeserver:11434'],
    ['nas.local/', 'http://nas.local:11434'],
    ['http://homeserver', 'http://homeserver:11434'],
    ['homeserver:8080', 'http://homeserver:8080'],
    ['[fd00::1]', 'http://[fd00::1]:11434'],
    ['https://homeserver', 'https://homeserver'],
    ['ollama.example.com', 'https://ollama.example.com'],
    ['http://ollama.example.com:11434', 'http://ollama.example.com:11434'],
    ['', ''],
  ])('%j becomes %s', (typed, address) => expect(completeOllamaAddress(typed)).toBe(address))

  it('stays safe outside the own network', () => {
    const problem = (text: string) => checkAddress(completeOllamaAddress(text))?.key
    expect(problem('192.168.1.20')).toBeUndefined()
    expect(problem('http://ollama.example.com')).toBe('settings.problem.https')
    expect(problem('https://me:secret@homeserver')).toBe('settings.problem.address')
    expect(problem('')).toBe('settings.problem.address')
  })

  it('can do without https', () => {
    expect(withoutHttps('https://homeserver')).toBe('http://homeserver:11434')
    expect(withoutHttps('https://192.168.1.2:1234')).toBe('http://192.168.1.2:1234')
  })
})

describe('file name pattern', () => {
  it('accepts known parts and plain text', () => {
    expect(checkFilenamePattern('{rank} - {title}_{ratio}')).toBeNull()
  })
  it('explains what is wrong', () => {
    expect(checkFilenamePattern(' ')?.key).toBe('settings.problem.required')
    expect(checkFilenamePattern('{titel}')?.key).toBe('settings.export.pattern.unknown')
    expect(checkFilenamePattern('{title')?.key).toBe('settings.export.pattern.unknown')
    expect(checkFilenamePattern('{title}/{rank}')?.key).toBe('settings.export.pattern.characters')
    expect(checkFilenamePattern('a'.repeat(201))?.key).toBe('settings.problem.too_long')
  })
  it('shows an example', () => {
    const values = { title: 'brood', rank: '1', ratio: '9x16', date: '2026-12-30', project: 'p' }
    expect(exampleFilename('{date} {title}_{ratio}', values)).toBe('2026-12-30 brood_9x16.mp4')
  })
})
