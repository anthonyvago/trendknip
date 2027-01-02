const SENTENCE_END = /[.!?…]["'”’)\]]*$/

/** The same as in the backend, `pipeline/transcript.py`: a period that ends no sentence. */
const ABBREVIATIONS = new Set(
  (
    'dr drs prof mr mrs ms mw dhr ir ing mgr st nr ' +
    'bv bijv vs ca resp incl excl d.w.z m.a.w o.a o.l.v t.o.v i.p.v t.a.v m.b.t i.v.m e.g i.e'
  ).split(' '),
)

function isAbbreviation(word: string): boolean {
  const text = word.replace(/^["'(“‘]+/, '')
  if (!text.endsWith('.') || text.endsWith('..')) return false
  return ABBREVIATIONS.has(text.slice(0, -1).toLowerCase()) || /^[A-HJ-Z]\.$/.test(text)
}

/** Whether a sentence ends with this word. */
export const endsSentence = (word: string) =>
  SENTENCE_END.test(word.trim()) && !isAbbreviation(word.trim())
