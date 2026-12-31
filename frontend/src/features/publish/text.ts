export interface PostText {
  title: string
  content: string
  /** As typed. `parseHashtags` turns it into a clean list. */
  hashtags: string
}

/** Clean, unique hashtags from free text: `ai, #Video ai` -> `#ai`, `#Video`. */
export function parseHashtags(text: string): string[] {
  const seen = new Set<string>()
  return text
    .split(/[\s,;#]+/)
    .map((word) => word.replace(/[^\p{L}\p{M}\p{N}_]/gu, ''))
    .filter((word) => {
      const name = word.toLowerCase()
      if (!name || seen.has(name)) return false
      seen.add(name)
      return true
    })
    .map((word) => `#${word}`)
}

/** Adds "Part 1 of 3" to the first line, which is what people see. */
export function addPart(text: string, part: string): string {
  if (!part) return text
  const [first = '', ...rest] = text.split('\n')
  return [first ? `${first} (${part})` : part, ...rest].join('\n')
}

const containsHashtag = (text: string, tag: string) =>
  parseHashtags((text.match(/#[^\s#]+/g) ?? []).join(' ')).some(
    (used) => used.toLowerCase() === tag.toLowerCase(),
  )

/** The text exactly as it is posted. What the user already typed in the text is not repeated. */
export function mergeText({ content, hashtags }: PostText, attribution = ''): string {
  const body = content.trim()
  const credit = attribution.trim()
  const tags = parseHashtags(hashtags).filter((tag) => !containsHashtag(body, tag))
  return [body, body.includes(credit) ? '' : credit, tags.join(' ')].filter(Boolean).join('\n\n')
}

/** The parts of a text that was posted, so it can be edited. The opposite of `mergeText`. */
export function splitText(posted: string, attribution = ''): Omit<PostText, 'title'> {
  const paragraphs = posted.split('\n\n')
  const last = paragraphs.at(-1) ?? ''
  const hashtags = /^#\S+( #\S+)*$/.test(last) ? last : ''
  const body = (hashtags ? paragraphs.slice(0, -1) : paragraphs).join('\n\n')
  const credit = attribution.trim()
  return {
    content: credit && body.endsWith(credit) ? body.slice(0, -credit.length).trimEnd() : body,
    hashtags,
  }
}
