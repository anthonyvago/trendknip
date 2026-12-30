import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './app/App'
import './app/styles.css'
import { detectLanguage, I18nProvider } from './i18n'
import { applyTheme, DEFAULT_DARK, DEFAULT_LIGHT } from './themes/themes'

applyTheme(matchMedia('(prefers-color-scheme: light)').matches ? DEFAULT_LIGHT : DEFAULT_DARK)

const queries = new QueryClient({
  // The backend runs on this computer: a retry seldom helps, and refetching on
  // focus would restart system checks every time the window is clicked.
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <I18nProvider language={detectLanguage()}>
      <QueryClientProvider client={queries}>
        <App />
      </QueryClientProvider>
    </I18nProvider>
  </StrictMode>,
)
