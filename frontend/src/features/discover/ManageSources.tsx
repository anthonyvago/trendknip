import { useEffect, useRef, useState, type FormEvent } from 'react'

import type { ApiError } from '../../api/client'
import {
  useAddSource,
  useDeleteSource,
  useFeedSources,
  useHiddenChannels,
  useHideChannel,
  useQuota,
  useUpdateSource,
  type FeedSource,
  type FeedSourcePatch,
  type SourceKind,
} from '../../api/discover'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { Button, Dialog, ErrorNote, Field, Select, TextInput, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useCategoryOptions } from './Filters'
import { formatMoment } from './format'
import { IntervalField, isTopicLimit, type Interval } from './IntervalField'
import { regionName, useRegionOptions } from './places'
import { Segmented } from './Segmented'
import { feedChanged } from './session'
import { sourceName } from './sources'

type Tab = SourceKind | 'hidden'
const TABS: Tab[] = ['topic', 'channel', 'popular', 'hidden']

interface Draft {
  label?: string
  params: FeedSource['params']
}

/** Too many topics for the daily quota. Offers the longer interval that does fit. */
function TopicLimit({ error, onFixed }: { error: ApiError; onFixed: () => void }) {
  const { t } = useI18n()
  const interval = useSettings().data?.discover.interval_hours ?? 3
  const update = useUpdateSettings()
  const quota = useQuota().data
  const suggested = error.data.suggested_interval as Interval | null
  const max = quota?.max_topics[String(suggested)]

  return (
    <div role="alert" className="grid justify-items-start gap-3 rounded-tk border border-bad px-4 py-3">
      <p>
        {t('discover.limit', { hours: interval, max: Number(error.data.max) })}{' '}
        {suggested && max
          ? t('discover.limit.longer', { hours: suggested, max })
          : t('discover.limit.full')}
      </p>
      {suggested && (
        <Button
          variant="primary"
          busy={update.isPending}
          onClick={() =>
            update.mutate({ discover: { interval_hours: suggested } }, { onSuccess: onFixed })
          }
        >
          {t('discover.limit.fix', { hours: suggested })}
        </Button>
      )}
    </div>
  )
}

function Problem({ error, onFixed }: { error: unknown; onFixed: () => void }) {
  return isTopicLimit(error) ? (
    <TopicLimit error={error} onFixed={onFixed} />
  ) : (
    <ErrorNote error={error} />
  )
}

/** Fields for one source, to add it or to change it. */
function SourceForm({
  kind,
  source,
  submitLabel,
  busy,
  onSubmit,
  onCancel,
}: {
  kind: SourceKind
  source?: FeedSource
  submitLabel: string
  busy: boolean
  onSubmit: (draft: Draft, done: () => void) => void
  onCancel?: () => void
}) {
  const { t } = useI18n()
  const home = useSettings().data?.discover.region ?? 'NL'
  const [label, setLabel] = useState(source?.label ?? '')
  const [query, setQuery] = useState(source?.params.query ?? '')
  const [channel, setChannel] = useState('')
  const [region, setRegion] = useState(source?.params.region ?? home)
  const [category, setCategory] = useState(source?.params.category_id ?? '')
  const categories = useCategoryOptions(region)
  const regions = useRegionOptions(region)
  const form = useRef<HTMLFormElement>(null)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const done = () => {
      setQuery('')
      setChannel('')
      form.current?.querySelector<HTMLElement>('input, select')?.focus()
    }
    // Left out, the source keeps following the country in the settings.
    const place = region === home ? {} : { region }
    if (kind === 'channel') {
      onSubmit({ params: { channel_id: channel.trim() } }, done)
    } else if (kind === 'topic') {
      onSubmit(
        { label: label.trim() || query.trim(), params: { query: query.trim(), ...place } },
        done,
      )
    } else {
      onSubmit({ params: { ...place, ...(category && { category_id: category }) } }, done)
    }
  }

  return (
    <form ref={form} onSubmit={submit} className="grid gap-3">
      {kind === 'channel' && (
        <Field label={t('discover.channel')} help={t('discover.channel.help')}>
          {(props) => (
            <TextInput
              {...props}
              required
              value={channel}
              placeholder="@"
              onChange={(event) => setChannel(event.target.value)}
            />
          )}
        </Field>
      )}
      {source && kind === 'topic' && (
        <Field label={t('discover.name')}>
          {(props) => (
            <TextInput
              {...props}
              value={label}
              onChange={(event) => setLabel(event.target.value)}
            />
          )}
        </Field>
      )}
      {kind !== 'channel' && (
        <div className="grid grid-cols-[minmax(0,3fr)_minmax(0,2fr)] gap-3">
          {kind === 'topic' ? (
            <Field label={t('discover.topic')}>
              {(props) => (
                <TextInput
                  {...props}
                  required
                  data-autofocus
                  value={query}
                  placeholder={t('discover.topic.example')}
                  onChange={(event) => setQuery(event.target.value)}
                />
              )}
            </Field>
          ) : (
            <Field label={t('discover.filter.category')}>
              {(props) => (
                <Select
                  {...props}
                  value={category}
                  onChange={(event) => setCategory(event.target.value)}
                >
                  <option value="">{t('discover.filter.category.any')}</option>
                  {categories.map(({ value, label }) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <Field label={t('discover.filter.region')}>
            {(props) => (
              <Select
                {...props}
                value={region}
                onChange={(event) => {
                  setRegion(event.target.value)
                  setCategory('')
                }}
              >
                {regions.map(({ value, label }) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
      )}
      <div className="flex gap-2">
        <Button type="submit" variant={source ? 'secondary' : 'primary'} busy={busy}>
          {submitLabel}
        </Button>
        {onCancel && (
          <Button variant="quiet" onClick={onCancel}>
            {t('discover.cancel')}
          </Button>
        )}
      </div>
    </form>
  )
}

/** Before a row disappears: continue at the row below or above it, or at the chosen tab. */
function focusNeighbour(row: Element | null | undefined) {
  const neighbour = row?.nextElementSibling ?? row?.previousElementSibling
  const target =
    neighbour?.querySelector('button') ??
    row?.closest('dialog')?.querySelector<HTMLElement>('[aria-pressed="true"]')
  target?.focus()
}

function SourceRow({ source }: { source: FeedSource }) {
  const i18n = useI18n()
  const { t, language } = i18n
  const errorText = useErrorText()
  const update = useUpdateSource()
  const remove = useDeleteSource()
  const categories = useCategoryOptions(source.params.region)
  const [mode, setMode] = useState<'show' | 'edit' | 'delete'>('show')
  const row = useRef<HTMLLIElement>(null)
  const focusButton = (action: string) =>
    row.current?.querySelector<HTMLElement>(`[data-action="${action}"]`)?.focus()

  // The buttons of the row make place for others, so the focus moves along.
  const previous = useRef(mode)
  useEffect(() => {
    if (previous.current === mode) return
    if (mode === 'show') focusButton(previous.current)
    else row.current?.querySelector<HTMLElement>('input, select, button')?.focus()
    previous.current = mode
  }, [mode])

  const change = (patch: FeedSourcePatch, onSuccess?: () => void) => {
    const asked = Date.now()
    update.mutate(
      { id: source.id, ...patch },
      {
        onSuccess: () => {
          if (patch.enabled !== false) feedChanged(asked)
          onSuccess?.()
        },
      },
    )
  }
  const { id, kind, enabled, params } = source
  const name = sourceName(source, i18n, categories)
  const details = [
    params.query?.toLowerCase() !== name.toLowerCase() && params.query,
    source.own && t('discover.own_channel'),
    kind === 'topic' && params.region && regionName(params.region, language),
  ].filter(Boolean)

  if (mode === 'edit') {
    return (
      <li ref={row} className="grid grid-cols-1 gap-3 py-3">
        <SourceForm
          kind={kind}
          source={source}
          submitLabel={t('discover.save_changes')}
          busy={update.isPending}
          onSubmit={(draft) => change(draft, () => setMode('show'))}
          onCancel={() => setMode('show')}
        />
        <Problem error={update.error} onFixed={() => setMode('show')} />
      </li>
    )
  }
  if (mode === 'delete') {
    return (
      <li ref={row} className="grid grid-cols-1 gap-3 py-3">
        <p>{t('discover.delete.confirm', { name })}</p>
        <ErrorNote error={remove.error} />
        <div className="flex gap-2">
          <Button
            variant="danger"
            busy={remove.isPending}
            onClick={() => remove.mutate(id, { onSuccess: () => focusNeighbour(row.current) })}
          >
            {t('discover.delete')}
          </Button>
          <Button variant="quiet" onClick={() => setMode('show')}>
            {t('discover.cancel')}
          </Button>
        </div>
      </li>
    )
  }
  return (
    <li ref={row} className="grid grid-cols-1 gap-2 py-2">
      <div className="flex items-center gap-1">
        <div className={`min-w-0 grow ${enabled ? '' : 'text-muted'}`}>
          <p className="truncate font-medium">{name}</p>
          <p className="truncate text-xs text-muted">
            {[...details, !enabled && t('discover.paused')].filter(Boolean).join(' · ')}
          </p>
          {source.last_error && enabled && (
            <p className="text-xs text-bad">{errorText(source.last_error)}</p>
          )}
        </div>
        <Button
          variant="quiet"
          className="px-2"
          data-action="pause"
          busy={update.isPending}
          aria-label={t(enabled ? 'discover.pause_name' : 'discover.resume_name', { name })}
          onClick={() => change({ enabled: !enabled })}
        >
          {t(enabled ? 'discover.pause' : 'discover.resume')}
        </Button>
        {kind === 'channel' && (
          <Button
            variant="quiet"
            className="px-2"
            aria-pressed={source.own}
            aria-label={t('discover.mark_own_name', { name })}
            busy={update.isPending}
            onClick={() => change({ own: !source.own })}
          >
            {t(source.own ? 'discover.mark_own.on' : 'discover.mark_own')}
          </Button>
        )}
        {kind !== 'channel' && (
          <Button
            variant="quiet"
            className="px-2"
            data-action="edit"
            aria-label={t('discover.edit_name', { name })}
            onClick={() => setMode('edit')}
          >
            {t('discover.edit')}
          </Button>
        )}
        <Button
          variant="quiet"
          className="px-2"
          data-action="delete"
          aria-label={t('discover.delete_name', { name })}
          onClick={() => setMode('delete')}
        >
          {t('discover.delete')}
        </Button>
      </div>
      <Problem
        error={update.error}
        onFixed={() => {
          focusButton('pause')
          change({ enabled: true })
        }}
      />
    </li>
  )
}

/** How often the feed updates, and what that costs of the daily quota. */
function TopicBudget() {
  const { t, language } = useI18n()
  const interval = useSettings().data?.discover.interval_hours
  const update = useUpdateSettings()
  const quota = useQuota().data
  if (!quota || !interval) return null
  const { used, limit, reserved } = quota.search

  return (
    <div className="grid gap-3 border-t border-line pt-4">
      <IntervalField
        value={interval}
        error={update.error}
        onChange={(interval_hours) => update.mutate({ discover: { interval_hours } })}
      />
      {!isTopicLimit(update.error) && <ErrorNote error={update.error} />}
      <p className="text-xs text-muted">
        {t('discover.quota', {
          used,
          limit,
          reserved,
          time: formatMoment(quota.resets_at, language),
        })}
      </p>
    </div>
  )
}

function SourceList({ kind }: { kind: SourceKind }) {
  const i18n = useI18n()
  const { t } = i18n
  const sources = useFeedSources()
  const add = useAddSource()
  const shown = (sources.data ?? []).filter((source) => source.kind === kind)
  const [submitAgain, setSubmitAgain] = useState<() => void>()
  const [notice, setNotice] = useState('')

  return (
    <>
      <SourceForm
        kind={kind}
        submitLabel={t(`discover.add.${kind}`)}
        busy={add.isPending}
        onSubmit={(draft, done) => {
          const submit = () => {
            const asked = Date.now()
            setNotice('')
            add.mutate(
              { kind, ...draft },
              {
                onSuccess: (source) => {
                  const present = shown.find(({ id }) => id === source.id)
                  if (present?.enabled) {
                    setNotice(t('discover.already_there', { name: sourceName(source, i18n) }))
                  } else {
                    feedChanged(asked)
                  }
                  done()
                },
              },
            )
          }
          setSubmitAgain(() => submit)
          submit()
        }}
      />
      <p role="status" className="text-muted empty:hidden">
        {notice}
      </p>
      <Problem error={add.error} onFixed={() => submitAgain?.()} />
      <ErrorNote error={sources.error} />
      {shown.length > 0 && (
        <ul className="divide-y divide-line border-t border-line">
          {shown.map((source) => (
            <SourceRow key={source.id} source={source} />
          ))}
        </ul>
      )}
      {kind === 'topic' && <TopicBudget />}
    </>
  )
}

function HiddenChannels() {
  const { t } = useI18n()
  const channels = useHiddenChannels()
  const hide = useHideChannel()
  if (channels.data && !channels.data.length) {
    return <p className="text-muted">{t('discover.hidden_channels.none')}</p>
  }
  return (
    <>
      <ErrorNote error={channels.error ?? hide.error} />
      <ul className="divide-y divide-line">
        {channels.data?.map((channel) => (
          <li key={channel.channel_id} className="flex items-center gap-2 py-2">
            <span className="min-w-0 grow truncate">
              {channel.channel_title ?? channel.channel_id}
            </span>
            <Button
              variant="quiet"
              aria-label={t('discover.show_channel_name', {
                channel: channel.channel_title ?? channel.channel_id,
              })}
              onClick={(event) => {
                focusNeighbour(event.currentTarget.closest('li'))
                hide.mutate({ channel, hidden: false })
              }}
            >
              {t('discover.show_channel')}
            </Button>
          </li>
        ))}
      </ul>
    </>
  )
}

/** Everything the feed is made of, in one place. */
export function ManageSources({ onClose }: { onClose: () => void }) {
  const { t } = useI18n()
  const [tab, setTab] = useState<Tab>('topic')
  return (
    <Dialog
      title={t('discover.manage')}
      onClose={onClose}
      footer={<Button onClick={onClose}>{t('discover.done')}</Button>}
    >
      <div className="grid grid-cols-1 gap-4">
        <Segmented
          label={t('discover.manage')}
          value={tab}
          options={TABS.map((value) => ({ value, label: t(`discover.tab.${value}`) }))}
          onChange={setTab}
        />
        {tab === 'hidden' ? <HiddenChannels /> : <SourceList key={tab} kind={tab} />}
      </div>
    </Dialog>
  )
}
