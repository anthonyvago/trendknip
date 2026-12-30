import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { PRIVACY_POLICY } from '../features/settings/privacyPolicy'
import { parseInline, parseMarkdown, slug } from './parseMarkdown'
import { Markdown } from './Markdown'

describe('parseMarkdown', () => {
  it('reads every kind of block', () => {
    const source =
      '# Title\n\n> Note\n> more\n\nSome text\ncontinues.\n\n- one\n- two\n  still two\n\n' +
      '| A | B |\n|---|---|\n| 1 | **2** |\n\n<!-- hidden\n\nnote -->\n\nEnd'
    expect(parseMarkdown(source).map((block) => block.type)).toEqual([
      'heading',
      'quote',
      'paragraph',
      'list',
      'table',
      'paragraph',
    ])
    expect(parseMarkdown(source)[3]).toEqual({
      type: 'list',
      items: [[{ type: 'text', text: 'one' }], [{ type: 'text', text: 'two still two' }]],
    })
  })

  it('reads marks inside each other', () => {
    expect(parseInline('see [**bold** `x`](https://a.example/b).')).toEqual([
      { type: 'text', text: 'see ' },
      {
        type: 'link',
        href: 'https://a.example/b',
        children: [
          { type: 'bold', children: [{ type: 'text', text: 'bold' }] },
          { type: 'text', text: ' ' },
          { type: 'code', text: 'x' },
        ],
      },
      { type: 'text', text: '.' },
    ])
  })

  it('makes the same anchors as GitHub', () => {
    expect(slug('Gegevens van YouTube')).toBe('gegevens-van-youtube')
    expect(slug('Data, from "YouTube"')).toBe('data-from-youtube')
  })
})

describe('Markdown', () => {
  it('never turns text into HTML or an unsafe link', () => {
    render(<Markdown source={'<img src=x onerror=alert(1)> [click](javascript:alert)'} />)
    expect(document.querySelector('img')).toBeNull()
    expect(screen.queryByRole('link')).toBeNull()
    expect(screen.getByText(/<img src=x/)).toBeTruthy()
  })
})

describe.each(['nl', 'en'] as const)('the privacy policy in %s', (language) => {
  it('names the YouTube API Services and leaves no marks or comments behind', () => {
    const { container } = render(<Markdown source={PRIVACY_POLICY[language]} />)
    const text = container.textContent ?? ''
    expect(text).toContain('YouTube API Services')
    expect(text).not.toMatch(/\*\*|<!--|\]\(|^#|\|---/)
  })

  it('has a heading for every link within the document', () => {
    const { container } = render(<Markdown source={PRIVACY_POLICY[language]} />)
    const ids = [...container.querySelectorAll('[id]')].map((element) => element.id)
    for (const [, anchor] of PRIVACY_POLICY[language].matchAll(/\]\(#([^)]+)\)/g)) {
      expect(ids.some((id) => id.endsWith(anchor!)), anchor).toBe(true)
    }
  })
})
