import { useId, useMemo, type ReactNode } from 'react'

import { openExternal } from '../api/bridge'
import { parseMarkdown, type Block, type Inline } from './parseMarkdown'

/** Shows one of our own documents. `topLevel` is the heading level of its title. */
export function Markdown({ source, topLevel = 2 }: { source: string; topLevel?: number }) {
  const prefix = useId()
  const blocks = useMemo(() => parseMarkdown(source), [source])
  return (
    <div className="grid gap-3 text-sm">
      {blocks.map((block, index) => (
        <BlockView key={index} block={block} prefix={prefix} topLevel={topLevel} />
      ))}
    </div>
  )
}

function BlockView({
  block,
  prefix,
  topLevel,
}: {
  block: Block
  prefix: string
  topLevel: number
}) {
  const inline = (parts: Inline[]) => <InlineView parts={parts} prefix={prefix} />
  switch (block.type) {
    case 'heading': {
      const Heading = `h${Math.min(6, topLevel + block.level - 1)}` as 'h2'
      return (
        <Heading
          id={prefix + block.id}
          tabIndex={-1}
          className={`font-display font-semibold ${block.level === 1 ? 'text-lg' : 'mt-3 text-base'}`}
        >
          {inline(block.children)}
        </Heading>
      )
    }
    case 'list':
      return (
        <ul className="grid list-disc gap-1.5 pl-5">
          {block.items.map((item, index) => (
            <li key={index}>{inline(item)}</li>
          ))}
        </ul>
      )
    case 'table':
      return (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr>
                {block.head.map((cell, index) => (
                  <th key={index} className="border-b border-muted py-2 pr-4 font-semibold">
                    {inline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, index) => (
                <tr key={index} className="align-top">
                  {row.map((cell, column) => (
                    <td key={column} className="border-b border-line py-2 pr-4">
                      {inline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )
    case 'quote':
      return (
        <blockquote className="border-l-2 border-line pl-3 text-muted">
          {inline(block.children)}
        </blockquote>
      )
    case 'paragraph':
      return <p>{inline(block.children)}</p>
  }
}

function InlineView({ parts, prefix }: { parts: Inline[]; prefix: string }): ReactNode {
  return parts.map((part, index) => {
    switch (part.type) {
      case 'text':
        return part.text
      case 'code':
        return (
          <code key={index} className="rounded-sm bg-line px-1 break-words">
            {part.text}
          </code>
        )
      case 'bold':
        return (
          <strong key={index} className="font-semibold">
            <InlineView parts={part.children} prefix={prefix} />
          </strong>
        )
      case 'link':
        return (
          <DocumentLink key={index} href={part.href} prefix={prefix}>
            <InlineView parts={part.children} prefix={prefix} />
          </DocumentLink>
        )
    }
  })
}

function DocumentLink({
  href,
  prefix,
  children,
}: {
  href: string
  prefix: string
  children: ReactNode
}) {
  const inDocument = href.startsWith('#')
  // Links to files in the repository lead nowhere in the app.
  if (!inDocument && !href.startsWith('https://')) return children
  const open = () => {
    if (!inDocument) return void openExternal(href)
    const heading = document.getElementById(prefix + decodeURIComponent(href.slice(1)))
    heading?.scrollIntoView()
    heading?.focus({ preventScroll: true })
  }
  return (
    // A button, because the router uses the part after # for its own addresses.
    <button
      type="button"
      role="link"
      onClick={open}
      className="cursor-pointer text-left underline underline-offset-2 hover:text-accent"
    >
      {children}
    </button>
  )
}
