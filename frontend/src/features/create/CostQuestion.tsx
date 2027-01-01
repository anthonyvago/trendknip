import { useAnswerCost, type Cost } from '../../api/create'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useSourceName } from './PictureSources'

/** Before the first cost, and again for every new one. Nothing is spent without an answer. */
export function CostQuestion({ creationId, cost }: { creationId: string; cost: Cost }) {
  const { t, language } = useI18n()
  const sourceName = useSourceName()
  const answer = useAnswerCost(creationId)
  const isSpeech = cost.items.every(({ unit }) => unit === 'characters')
  const money = (amount: number) =>
    amount.toLocaleString(language, { style: 'currency', currency: cost.currency })
  return (
    <section
      aria-label={t('create.cost')}
      className="grid gap-3 rounded-tk border border-accent bg-surface px-4 py-3 text-sm"
    >
      <p className="font-medium">
        {isSpeech
          ? t('voices.cost', { amount: money(cost.amount) })
          : t(cost.exact ? 'create.cost.exact' : 'create.cost.about', {
              amount: money(cost.amount),
            })}
      </p>
      <ul className="grid gap-1 text-muted">
        {cost.items.map(({ source, count, amount, unit }) => (
          <li key={`${source}-${unit}`}>
            {unit === 'characters'
              ? t('voices.cost.item', {
                  count,
                  name: source === 'elevenlabs' ? 'ElevenLabs' : 'Google',
                  amount: money(amount),
                })
              : t(source === 'ai_video' ? 'create.cost.videos' : 'create.cost.item', {
                  count,
                  source: sourceName(source),
                  amount: money(amount),
                })}
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted">{t('create.cost.account')}</p>
      <ErrorNote error={answer.error} />
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" busy={answer.isPending} onClick={() => answer.mutate(true)}>
          {t('create.cost.yes', { amount: money(cost.amount) })}
        </Button>
        <Button busy={answer.isPending} onClick={() => answer.mutate(false)}>
          {t(isSpeech ? 'voices.cost.no' : 'create.cost.no')}
        </Button>
      </div>
    </section>
  )
}
