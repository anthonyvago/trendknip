/** Whether a title does its work: whole, short enough, and without the ending. */
import type { Clip, TranscriptWord } from '../../api/clips'

export const TITLE_LENGTH = 60

/** A title that stops here was cut off. Dutch and English. */
const UNFINISHED = new Set(
  (
    'de het een en of maar van in op met voor door naar aan bij om te dat die als dan zijn mijn jouw ' +
    'the a an and or but of in on with for by to at from that which if than my your his her its'
  ).split(' '),
)
const COMMON = new Set(
  (
    'maar deze niet geen naar voor door over onder wordt werd waren heeft hebben alles altijd toen ' +
    'this that with from they their there were have been what when your about would could never always then'
  ).split(' '),
)
const SENTENCE_END = /[.!?…]["'”’)]*$/

const wordsOf = (text: string) =>
  text
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean)
const telling = (text: string) => wordsOf(text).filter((word) => word.length > 3 && !COMMON.has(word))

/** The sentence that ends with this word, and what is said in the clip before it. */
function pointOf(words: readonly TranscriptWord[], clip: Pick<Clip, 'start_word' | 'payoff_word'>) {
  const end = words.findIndex(({ index }) => index === clip.payoff_word)
  if (end < 0) return null
  let start = end
  while (start > 0 && !SENTENCE_END.test(words[start - 1]!.original)) start -= 1
  const text = (part: readonly TranscriptWord[]) => part.map(({ original }) => original).join(' ')
  return {
    point: text(words.slice(start, end + 1)),
    before: text(words.slice(0, start).filter(({ index }) => index >= clip.start_word)),
  }
}

export type TitleProblem = 'unfinished' | 'reveals' | 'long'

export function titleProblem(
  title: string,
  words: readonly TranscriptWord[],
  clip: Pick<Clip, 'start_word' | 'payoff_word'>,
): TitleProblem | null {
  const text = title.trim()
  if (/(…|\.\.\.|[,;:–-])$/.test(text) || UNFINISHED.has(wordsOf(text).at(-1) ?? '')) {
    return 'unfinished'
  }
  const found = pointOf(words, clip)
  if (found) {
    const before = new Set(telling(found.before))
    const news = new Set(telling(found.point).filter((word) => !before.has(word)))
    const own = new Set(telling(text))
    const given = [...own].filter((word) => news.has(word)).length
    if (given >= 2 || (given === 1 && own.size <= 2)) return 'reveals'
  }
  return text.length > TITLE_LENGTH ? 'long' : null
}
