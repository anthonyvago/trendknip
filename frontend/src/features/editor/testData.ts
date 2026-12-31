import type { CaptionStyle, Clip, TranscriptWord } from '../../api/clips'

export const makeClip = (id: string, fields: Partial<Clip> = {}): Clip => ({
  id,
  job_id: 'job',
  rank: 1,
  start_s: 0,
  end_s: 10,
  duration_s: 10,
  start_word: 0,
  end_word: 9,
  title: 'Titel',
  hook: '',
  score: 80,
  reason: '',
  status: 'candidate',
  provider: 'quick',
  caption_style: 'bold_pop',
  caption_position: null,
  ratio: '9:16',
  framing: { mode: 'auto', x: 0.5, y: 0.5 },
  logo: null,
  title_card: { show: 'never', text: null },
  word_edits: {},
  pauses: 'keep',
  kept_pauses: [],
  exports: [],
  titles: [],
  opening_text: '',
  opening: { text: '', warnings: [], better_start_word: null },
  payoff_word: null,
  ...fields,
})

/** One word per second, each lasting 0.8 seconds. */
export const makeWords = (texts: string[]): TranscriptWord[] =>
  texts.map((text, index) => ({ index, text, original: text, start: index, end: index + 0.8 }))

export const makeStyle = (fields: Partial<CaptionStyle> = {}): CaptionStyle => ({
  id: 'style',
  name: 'Style',
  builtin: true,
  font: 'Anton',
  size: 0.05,
  primary: '#FFFFFF',
  accent: '#FFE500',
  outline: '#000000',
  outline_width: 4,
  shadow: 0,
  bold: false,
  all_caps: true,
  position: 0.25,
  words_per_line: 4,
  animation: 'scale',
  scale_percent: 120,
  box: null,
  css_font_scale: 0.6,
  ...fields,
})
