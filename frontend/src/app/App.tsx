import { useI18n } from '../i18n'

export function App() {
  const { t } = useI18n()
  return (
    <main className="grid min-h-screen place-content-center gap-2 p-8 text-center">
      <h1 className="font-display text-3xl font-bold">{t('app.name')}</h1>
      <p className="text-muted">{t('app.foundation')}</p>
    </main>
  )
}
