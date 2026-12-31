import { translate, type Language } from '../i18n'

/** The texts of the menu in the system tray. */
export const trayLabels = (language: Language) => ({
  open: translate(language, 'tray.open'),
  quit: translate(language, 'tray.quit'),
  failed: translate(language, 'tray.failed'),
})
