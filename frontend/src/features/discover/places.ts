import { useMemo } from 'react'

import { useRegions } from '../../api/discover'
import { useSettings } from '../../api/settings'
import { useI18n, type Language } from '../../i18n'

/**
 * Countries to choose from while there is no key. With a key, YouTube's own list
 * (i18nRegions.list) is used. This one is not checked against it.
 */
const REGIONS = (
  'AE AR AT AU AZ BA BD BE BG BH BO BR BY CA CH CL CO CR CY CZ DE DK DO DZ EC EE EG ES FI FR GB ' +
  'GE GH GR GT HK HN HR HU ID IE IL IN IQ IS IT JM JO JP KE KH KR KW KZ LA LB LI LK LT LU LV LY ' +
  'MA ME MK MT MX MY NG NI NL NO NP NZ OM PA PE PG PH PK PL PR PT PY QA RO RS RU SA SE SG SI SK ' +
  'SN SV TH TN TR TW TZ UA UG US UY VE VN YE ZA ZW'
).split(' ')
const LANGUAGES = 'nl en de fr es pt it pl tr ar hi ja ko'.split(' ')

const nameOf = (type: 'region' | 'language') => (code: string, language: Language) =>
  new Intl.DisplayNames(language, { type }).of(code) ?? code
export const regionName = nameOf('region')
export const languageName = nameOf('language')

export interface Option {
  value: string
  label: string
}

const sorted = (codes: string[], name: typeof regionName, language: Language) =>
  codes
    .map((value): Option => ({ value, label: name(value, language) }))
    .sort((a, b) => a.label.localeCompare(b.label, language))

export const languageOptions = (language: Language) => sorted(LANGUAGES, languageName, language)

/** The countries of YouTube, and always the one that is chosen now. */
export function useRegionOptions(current: string): Option[] {
  const { language } = useI18n()
  const hasKey = useSettings().data?.keys_present.youtube_api_key ?? false
  const regions = useRegions(hasKey).data
  const codes = regions?.length ? regions : REGIONS
  return useMemo(
    () => sorted([...new Set([...codes, current])], regionName, language),
    [codes, current, language],
  )
}
