import type { Language } from '../../i18n'

/** Countries and languages to choose from. Their names come from the system. */
const REGIONS =
  'NL BE DE FR GB IE US CA AU NZ ES PT IT AT CH LU DK SE NO FI PL CZ HU RO GR TR MA ZA BR MX AR IN ID JP KR'
const LANGUAGES = 'nl en de fr es pt it pl tr ar hi ja ko'

const nameOf = (type: 'region' | 'language') => (code: string, language: Language) =>
  new Intl.DisplayNames(language, { type }).of(code) ?? code
export const regionName = nameOf('region')
export const languageName = nameOf('language')

export interface Option {
  value: string
  label: string
}

const options = (codes: string, name: typeof regionName) => (language: Language) =>
  codes
    .split(' ')
    .map((value): Option => ({ value, label: name(value, language) }))
    .sort((a, b) => a.label.localeCompare(b.label, language))
export const regionOptions = options(REGIONS, regionName)
export const languageOptions = options(LANGUAGES, languageName)
