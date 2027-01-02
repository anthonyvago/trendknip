import { useI18n } from '../../i18n'
import type { useAddVideos } from './useAddVideos'

type Adding = NonNullable<ReturnType<typeof useAddVideos>['adding']>

export function useAddingText() {
  const { t } = useI18n()
  return ({ name, number, total }: Adding) =>
    total > 1 ? t('projects.adding.of', { number, total, name }) : t('projects.adding', { name })
}
