import { useRef, useState, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'

import {
  useResults,
  useSaveResult,
  type ChannelResults,
  type Comparison,
  type Figures,
  type ResultRow,
} from '../../api/results'
import type { Language } from '../../i18n'
import { useI18n } from '../../i18n'
import { Button, Card, EmptyState } from '../../components/ui'
import { LINKS } from '../settings/links'
import { FIELDS, readFigure, type Field } from './figures'
import { PublishError } from './parts'
import { ExternalLink } from './postiz'

const EMPTY: Figures = {
  views: null,
  engaged_views: null,
  viewed_percent: null,
  average_percent: null,
}

const written = (value: number | null, language: Language) =>
  value === null ? '' : value.toLocaleString(language, { maximumFractionDigits: 1 })

/** One clip. Saves by itself, and Enter goes to the same figure of the next clip. */
function Row({ row }: { row: ResultRow }) {
  const { t, language } = useI18n()
  const save = useSaveResult()
  const known = row.figures ?? EMPTY
  const [texts, setTexts] = useState<Record<Field, string>>(
    () =>
      Object.fromEntries(FIELDS.map((field) => [field, written(known[field], language)])) as Record<
        Field,
        string
      >,
  )
  const values = FIELDS.map((field) => readFigure(field, texts[field]))
  const wrong = FIELDS.filter((_, index) => values[index] === undefined)

  const store = () => {
    const changed = FIELDS.some((field, index) => values[index] !== known[field])
    if (wrong.length > 0 || !changed) return
    const figures = Object.fromEntries(
      FIELDS.map((field, index) => [field, values[index]]),
    ) as unknown as Figures
    save.mutate({ clip_id: row.clip_id, channel_id: row.channel_id, figures })
  }
  const toNextClip = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key !== 'Enter') return
    const { field } = event.currentTarget.dataset
    const next = event.currentTarget.closest('tr')?.nextElementSibling
    const input = next?.querySelector<HTMLInputElement>(`[data-field="${field}"]`)
    if (input) input.focus()
    else store()
  }

  return (
    <tr className="border-t border-line align-top">
      <th scope="row" className="min-w-40 py-2.5 pr-3 text-left font-normal">
        <span className="line-clamp-2 text-sm font-medium break-words">{row.clip_title}</span>
        <span className="block text-xs text-muted">
          {row.published_at
            ? new Date(row.published_at).toLocaleDateString(language, { dateStyle: 'medium' })
            : row.source_title}
        </span>
        {save.error ? (
          <PublishError error={save.error} />
        ) : (
          <span role="status" className={`text-xs ${wrong.length ? 'text-bad' : 'text-muted'}`}>
            {wrong.length > 0
              ? t('publish.figures.wrong', {
                  names: wrong.map((field) => t(`publish.figures.${field}`)).join(', '),
                })
              : save.isSuccess && t('publish.figures.saved')}
          </span>
        )}
      </th>
      {FIELDS.map((field, index) => (
        <td key={field} className="px-1 py-2.5">
          <input
            className="input min-w-20 text-right tabular-nums aria-invalid:border-bad"
            inputMode="decimal"
            data-field={field}
            aria-label={`${t(`publish.figures.${field}`)}: ${row.clip_title}`}
            aria-invalid={values[index] === undefined}
            value={texts[field]}
            onChange={(event) => setTexts({ ...texts, [field]: event.target.value })}
            onBlur={store}
            onKeyDown={toNextClip}
          />
        </td>
      ))}
    </tr>
  )
}

/** From how many clips the app compares, and after how many more again. */
interface Moments {
  enough: number
  step: number
}

function useComparisonText() {
  const { t, language } = useI18n()
  return ({ subject, metric, verdict, ...found }: Comparison): string => {
    const split = written(found.split, language)
    if (verdict === 'too_few') return t('publish.learn.too_few')
    const medians = {
      first: written(found.first_median, language),
      second: written(found.second_median, language),
    }
    if (verdict === 'unclear') return t('publish.learn.unclear', medians)
    const isFirst = verdict === 'first'
    return t(`publish.learn.${metric}`, {
      group: t(`publish.learn.${subject}.${verdict}`, { split }),
      better: isFirst ? medians.first : medians.second,
      worse: isFirst ? medians.second : medians.first,
    })
  }
}

/** Honest about what a handful of clips can show. */
function Lessons({ channel, enough, step }: { channel: ChannelResults } & Moments) {
  const { t, language } = useI18n()
  const { comparisons, filled } = channel
  const text = useComparisonText()
  return (
    <section aria-label={t('publish.learn.title')} className="grid gap-3 border-t border-line pt-4">
      <h3 className="font-semibold">{t('publish.learn.title')}</h3>
      {filled < enough ? (
        <p className="text-sm">{t('publish.learn.wait', { enough, step, filled })}</p>
      ) : (
        <>
          <dl className="grid gap-3 text-sm">
            {comparisons.map((comparison) => (
              <div key={comparison.subject}>
                <dt className="font-medium">{t(`publish.learn.${comparison.subject}`)}</dt>
                <dd className={comparison.verdict === 'too_few' ? 'text-muted' : ''}>
                  {text(comparison)}
                </dd>
                {comparison.older && (
                  <dd className="text-muted">
                    {t('publish.learn.older', {
                      group: t(`publish.learn.${comparison.subject}.${comparison.older}`, {
                        split: written(comparison.split, language),
                      }),
                    })}
                  </dd>
                )}
              </div>
            ))}
          </dl>
          <div className="grid max-w-prose gap-1.5 text-xs text-muted">
            <p>{t('publish.learn.caution')}</p>
            <p>{t('publish.learn.chance')}</p>
            <p>{t('publish.learn.again', { step, filled })}</p>
          </div>
        </>
      )}
    </section>
  )
}

function Channel({ channel, ...moments }: { channel: ChannelResults } & Moments) {
  const { t } = useI18n()
  const table = useRef<HTMLTableElement>(null)
  const missing = channel.rows.find(({ figures }) => figures === null)
  const toFirstMissing = () => {
    const index = channel.rows.indexOf(missing!)
    table.current?.querySelectorAll<HTMLElement>('[data-field="views"]')[index]?.focus()
  }
  return (
    <Card className="grid grid-cols-1 gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-lg font-semibold">
          {channel.channel_name || t('publish.figures.by_hand')}
        </h2>
        {missing && <Button onClick={toFirstMissing}>{t('publish.figures.next')}</Button>}
      </div>
      <div className="overflow-x-auto">
        <table ref={table} className="w-full">
          <thead>
            <tr className="text-xs text-muted">
              <th scope="col" className="pb-2 text-left font-medium">
                {t('publish.figures.clip')}
              </th>
              {FIELDS.map((field) => (
                <th key={field} scope="col" className="px-1 pb-2 text-right font-medium">
                  {t(`publish.figures.${field}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {channel.rows.map((row) => (
              <Row key={row.clip_id} row={row} />
            ))}
          </tbody>
        </table>
      </div>
      <Lessons channel={channel} {...moments} />
    </Card>
  )
}

/** The user types what YouTube Studio shows, and the app compares their own clips. */
export function FiguresView() {
  const { t } = useI18n()
  const results = useResults()
  const { channels, ...moments } = results.data ?? { enough: 0, step: 0 }
  return (
    <div className="grid gap-5">
      <details className="max-w-prose text-sm">
        <summary className="w-fit cursor-pointer font-medium">{t('publish.figures.where')}</summary>
        <ol className="mt-2 grid list-decimal gap-1.5 pl-5">
          <li>{t('publish.figures.where.1')}</li>
          <li>{t('publish.figures.where.2')}</li>
          <li>{t('publish.figures.where.3')}</li>
          <li>{t('publish.figures.where.4')}</li>
        </ol>
        <div className="mt-3">
          <ExternalLink url={LINKS.youtubeStudio} label={t('publish.figures.studio')} />
        </div>
      </details>
      <p className="max-w-prose text-sm text-muted">{t('publish.figures.local')}</p>
      <PublishError error={results.error} />
      {channels?.length === 0 && (
        <EmptyState title={t('publish.figures.none')} text={t('publish.figures.none.text')}>
          <Link to="/projects" className="btn btn-secondary">
            {t('publish.file.projects')}
          </Link>
        </EmptyState>
      )}
      {channels?.map((channel) => (
        <Channel key={channel.channel_id} channel={channel} {...moments} />
      ))}
    </div>
  )
}
