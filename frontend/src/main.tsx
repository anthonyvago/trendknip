import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './app/App'
import './app/styles.css'
import { detectLanguage, I18nProvider } from './i18n'
import { applyTheme, DEFAULT_DARK, DEFAULT_LIGHT } from './themes/themes'

applyTheme(matchMedia('(prefers-color-scheme: light)').matches ? DEFAULT_LIGHT : DEFAULT_DARK)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <I18nProvider language={detectLanguage()}>
      <App />
    </I18nProvider>
  </StrictMode>,
)
