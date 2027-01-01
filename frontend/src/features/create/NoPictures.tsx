import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { PictureSources } from './PictureSources'

/** A video with real pictures, and no source of them yet. Every way out is right here. */
export function NoPictures({
  value,
  onChange,
  onDrawn,
}: {
  value: string[]
  onChange: (sources: string[]) => void
  onDrawn: () => void
}) {
  const { t } = useI18n()
  return (
    <section
      aria-label={t('create.real.title')}
      className="grid gap-3 rounded-tk border border-accent bg-surface px-4 py-3 text-sm"
    >
      <h2 className="font-display font-semibold">{t('create.real.title')}</h2>
      <p>{t('create.real.text')}</p>
      <ol className="grid list-decimal gap-1 pl-5">
        <li>{t('create.real.step1')}</li>
        <li>{t('create.real.step2')}</li>
        <li>{t('create.real.step3')}</li>
      </ol>
      <PictureSources real withSettings value={value} onChange={onChange} />
      <div>
        <Button onClick={onDrawn}>{t('create.real.drawn')}</Button>
      </div>
    </section>
  )
}
