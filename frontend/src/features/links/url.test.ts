import { describe, expect, it } from 'vitest'

import { completeLink, looksLikeLink } from './url'

describe('looksLikeLink', () => {
  it.each([
    'https://www.youtube.com/watch?v=abc',
    ' https://videos.example.com/a \n',
    'youtu.be/abc',
    'www.example.com/video',
    'm.youtube.com/watch?v=abc',
  ])('recognises %s', (text) => expect(looksLikeLink(text)).toBe(true))

  it.each(['', 'moestuin', 'see https://example.com', 'https://a.com https://b.com', '/tmp/a.mp4'])(
    'leaves other text alone: %s',
    (text) => expect(looksLikeLink(text)).toBe(false),
  )
})

describe('completeLink', () => {
  it.each([
    ['youtu.be/abc', 'https://youtu.be/abc'],
    ['http://example.com/a', 'https://example.com/a'],
    [' https://example.com/a ', 'https://example.com/a'],
    // Not ours to repair: the backend explains what is wrong with it.
    ['file:///etc/passwd', 'file:///etc/passwd'],
  ])('%s becomes %s', (text, link) => expect(completeLink(text)).toBe(link))
})
