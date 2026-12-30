import { expect, it } from 'vitest'

import { mergeText, parseHashtags } from './text'

it('cleans up hashtags', () => {
  expect(parseHashtags('ai, #Video ai  #één-ding #')).toEqual(['#ai', '#Video', '#éénding'])
  expect(parseHashtags('#a#b')).toEqual(['#a', '#b'])
  expect(parseHashtags('  ')).toEqual([])
})

it('puts text, attribution, and hashtags together', () => {
  const text = { title: '', content: ' Kijk dit. ', hashtags: 'ai video' }
  expect(mergeText(text)).toBe('Kijk dit.\n\n#ai #video')
  expect(mergeText(text, 'Bron: Maker, CC BY')).toBe(
    'Kijk dit.\n\nBron: Maker, CC BY\n\n#ai #video',
  )
  expect(mergeText({ title: '', content: '', hashtags: '' }, ' ')).toBe('')
})

it('repeats nothing that is already in the text', () => {
  const text = { title: '', content: 'Met #AI. Bron: Maker', hashtags: '#ai #aikido' }
  expect(mergeText(text, 'Bron: Maker')).toBe('Met #AI. Bron: Maker\n\n#aikido')
})
