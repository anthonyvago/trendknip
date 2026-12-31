import type { Clip, TranscriptWord } from '../../api/clips'
import { useI18n } from '../../i18n'
import { Section } from './Section'
import { TITLE_LENGTH, titleProblem } from './titles'

/** The suggested titles, and whether the chosen one does its work. */
export function TitleChoice({
  clip,
  words,
  onTitle,
}: {
  clip: Clip
  words: readonly TranscriptWord[]
  onTitle: (title: string) => void
}) {
  const { t } = useI18n()
  const problem = titleProblem(clip.title, words, clip)
  const { length } = clip.title.trim()
  return (
    <Section
      name="title"
      title={t('editor.titles')}
      summary={t(problem ? `editor.titles.short.${problem}` : 'editor.titles.length', {
        count: length,
      })}
    >
      {clip.titles.length > 0 && (
        <ul className="grid gap-1" aria-label={t('editor.titles.suggestions')}>
          {clip.titles.map((title) => (
            <li key={title}>
              <button
                type="button"
                aria-pressed={title === clip.title}
                onClick={() => onTitle(title)}
                className={`w-full cursor-pointer rounded-tk border px-2 py-1.5 text-left text-xs hover:border-muted ${
                  title === clip.title ? 'border-accent font-semibold' : 'border-line'
                }`}
              >
                {title}
              </button>
            </li>
          ))}
        </ul>
      )}
      <div role="status" className="text-xs text-muted">
        <p className="tabular-nums">
          {t('editor.titles.of', { count: length, limit: TITLE_LENGTH })}
        </p>
        {problem && <p>{t(`editor.titles.${problem}`)}</p>}
      </div>
      <p className="text-xs text-muted">{t('editor.titles.own')}</p>
    </Section>
  )
}
