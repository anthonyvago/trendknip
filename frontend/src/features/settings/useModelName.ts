import { hasMessage, useI18n } from '../../i18n'

/** Plain names for the speech models. An unknown one keeps its own name. */
export function useModelName() {
  const { t } = useI18n()
  return (id: string) => {
    const key = `settings.model.${id}`
    return hasMessage(key) ? t(key) : id
  }
}
