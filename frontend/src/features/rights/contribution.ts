import type { Contribution, Source } from '../../api/projects'
import type { useI18n } from '../../i18n'

export const CONTRIBUTIONS: Contribution[] = ['voice', 'intro', 'own_material']

/** What the user said to add to a video of someone else, or null when the question was not answered. */
export function contributionText(
  rights: Source['rights'] | undefined,
  { t, language }: Pick<ReturnType<typeof useI18n>, 't' | 'language'>,
): string | null {
  if (!rights?.contribution || rights.basis === 'own' || rights.basis === 'made') return null
  return new Intl.ListFormat(language).format(
    rights.contribution.map((item) => t(`rights.contribution.${item}.short`)),
  )
}
