import type { CaptionStyle } from '../../api/clips'
import { hasMessage, useI18n } from '../../i18n'

/** Built-in styles have a name in the language of the user. */
export function useStyleName() {
  const { t } = useI18n()
  return ({ id, name }: Pick<CaptionStyle, 'id' | 'name'>) => {
    const key = `customise.style.name.${id}`
    return hasMessage(key) ? t(key) : name
  }
}
