import english from '../../../../docs/PRIVACY.md?raw'
import dutch from '../../../../docs/PRIVACY.nl.md?raw'
import type { Language } from '../../i18n'

/** The complete privacy policy. The files in docs are the only source. */
export const PRIVACY_POLICY: Record<Language, string> = { nl: dutch, en: english }
