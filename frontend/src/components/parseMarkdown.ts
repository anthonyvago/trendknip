/**
 * Reads the small part of Markdown our own documents use: headings, paragraphs,
 * quotes, lists, tables, bold, code, and links. The result is plain data, so nothing
 * in a document can become HTML.
 */
export type Inline =
  | { type: 'text'; text: string }
  | { type: 'code'; text: string }
  | { type: 'bold'; children: Inline[] }
  | { type: 'link'; href: string; children: Inline[] }

export type Block =
  | { type: 'heading'; level: number; id: string; children: Inline[] }
  | { type: 'paragraph' | 'quote'; children: Inline[] }
  | { type: 'list'; items: Inline[][] }
  | { type: 'table'; head: Inline[][]; rows: Inline[][][] }

const INLINE = /`([^`]+)`|\*\*(.+?)\*\*|\[((?:[^[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)/g

export function parseInline(text: string): Inline[] {
  const parts: Inline[] = []
  let end = 0
  const plain = (until: number) => {
    if (until > end) parts.push({ type: 'text', text: text.slice(end, until) })
  }
  for (const match of text.matchAll(INLINE)) {
    const [whole, code, bold, label, href] = match
    plain(match.index)
    end = match.index + whole.length
    if (code !== undefined) parts.push({ type: 'code', text: code })
    else if (bold !== undefined) parts.push({ type: 'bold', children: parseInline(bold) })
    else parts.push({ type: 'link', href: href!, children: parseInline(label!) })
  }
  plain(text.length)
  return parts
}

/** The same anchors GitHub makes, so links within a document keep working. */
export const slug = (heading: string) =>
  heading
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s-]/gu, '')
    .trim()
    .replace(/\s/g, '-')

const cells = (row: string) =>
  row
    .trim()
    .replace(/^\||\|$/g, '')
    .split('|')
    .map((cell) => parseInline(cell.trim()))

function parseBlock(lines: string[]): Block {
  const first = lines[0]!
  const heading = /^(#{1,6}) (.+)$/.exec(first)
  if (heading) {
    const [, marks, text] = heading
    return { type: 'heading', level: marks!.length, id: slug(text!), children: parseInline(text!) }
  }
  if (first.startsWith('|') && /^\|[\s:|-]+\|$/.test(lines[1] ?? '')) {
    return { type: 'table', head: cells(first), rows: lines.slice(2).map(cells) }
  }
  if (first.startsWith('- ')) {
    const items = lines.join('\n').slice(2).split(/\n- /)
    return { type: 'list', items: items.map((item) => parseInline(item.replace(/\s*\n\s*/g, ' '))) }
  }
  if (first.startsWith('>')) {
    const text = lines.map((line) => line.replace(/^> ?/, '')).join(' ')
    return { type: 'quote', children: parseInline(text) }
  }
  return { type: 'paragraph', children: parseInline(lines.join(' ')) }
}

export function parseMarkdown(source: string): Block[] {
  return source
    .replace(/\r\n/g, '\n')
    .replace(/<!--[\s\S]*?-->/g, '')
    .split(/\n\s*\n/)
    .map((block) => block.split('\n').filter((line) => line.trim() !== ''))
    .filter((lines) => lines.length > 0)
    .map(parseBlock)
}
