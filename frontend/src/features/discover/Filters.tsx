import { useRef } from 'react'

import {
  useCategories,
  useFeedSources,
  type FeedFilters,
  type FeedSource,
} from '../../api/discover'
import { useSettings } from '../../api/settings'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { languageOptions, regionName, type Option } from './places'
import { sourceName } from './sources'

/**
 * The filters that change the list. Saved and hidden videos are shown whatever
 * source or country they came from.
 */
export const activeFilters = ({ view, source, region, ...others }: FeedFilters) =>
  Object.values(view === 'default' ? { source, region, ...others } : others).filter(
    (value) => value !== undefined,
  )

type SetFilters = (patch: Partial<FeedFilters>) => void

/** Categories have no fixed names: YouTube decides them per country. */
export function useCategoryOptions(region?: string): Option[] {
  const settings = useSettings().data
  const hasKey = settings?.keys_present.youtube_api_key ?? false
  const categories = useCategories(region ?? settings?.discover.region ?? 'NL', hasKey).data ?? []
  return categories.map(({ id, title }) => ({ value: id, label: title }))
}

function Chip({
  active,
  onClick,
  children,
}: {
  active: boolean
  onClick: () => void
  children: string
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`max-w-52 shrink-0 cursor-pointer truncate rounded-full border px-3.5 py-1.5 text-sm font-medium ${
        active
          ? 'border-text bg-text text-bg'
          : 'border-line text-text hover:border-muted'
      }`}
    >
      {children}
    </button>
  )
}

export function SourceChips({
  selected,
  onSelect,
  onManage,
}: {
  selected: string | undefined
  onSelect: (source: string | undefined) => void
  onManage: () => void
}) {
  const i18n = useI18n()
  const { t } = i18n
  const sources = (useFeedSources().data ?? []).filter(({ enabled }) => enabled)
  const popular = sources.filter(({ kind }) => kind === 'popular')
  const categories = useCategoryOptions()
  const name = (source: FeedSource) =>
    source === popular[0] && popular.length === 1
      ? t('discover.popular')
      : sourceName(source, i18n, categories)

  return (
    <div className="flex items-center gap-2">
      <div
        role="group"
        aria-label={t('discover.sources')}
        className="-m-1 flex min-w-0 gap-2 overflow-x-auto p-1 [scrollbar-width:none]"
      >
        <Chip active={!selected} onClick={() => onSelect(undefined)}>
          {t('discover.all')}
        </Chip>
        {[...popular, ...sources.filter(({ kind }) => kind !== 'popular')].map((source) => (
          <Chip
            key={source.id}
            active={selected === source.id}
            onClick={() => onSelect(source.id)}
          >
            {name(source)}
          </Chip>
        ))}
      </div>
      <Button variant="quiet" className="shrink-0" onClick={onManage}>
        {t('discover.add_topic')}
      </Button>
    </div>
  )
}

function FilterSelect({
  label,
  any,
  value,
  options,
  onChange,
}: {
  label: string
  /** Text when nothing is filtered. It names the filter, so no label is needed beside it. */
  any: string
  value: string | number | undefined
  options: Option[]
  onChange: (value: string | undefined) => void
}) {
  return (
    <select
      aria-label={label}
      value={value ?? ''}
      onChange={(event) => onChange(event.target.value || undefined)}
      className={`h-8 max-w-44 cursor-pointer rounded-tk border bg-bg px-1 text-[0.8125rem] [field-sizing:content] ${
        value === undefined ? 'border-line text-muted' : 'border-muted font-medium text-text'
      }`}
    >
      <option value="">{any}</option>
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  )
}

const DAYS = [1, 7, 30]
const MINUTES = [5, 10, 20, 30, 60]
const toNumber = (value: string | undefined) => (value === undefined ? undefined : Number(value))

export function FilterBar({
  filters,
  setFilters,
  onClear,
}: {
  filters: FeedFilters
  setFilters: SetFilters
  onClear: () => void
}) {
  const { t, language } = useI18n()
  const sources = useFeedSources().data ?? []
  // Only countries the feed follows: any other would always give an empty list.
  const regions = [...new Set(sources.flatMap(({ params }) => params.region ?? []))]
  const categories = useCategoryOptions(filters.region)
  const active = activeFilters({ ...filters, source: undefined }).length > 0
  const group = useRef<HTMLDivElement>(null)

  return (
    <div
      ref={group}
      role="group"
      aria-label={t('discover.filters')}
      className="flex flex-wrap items-center gap-2"
    >
      {filters.view === 'default' && (
        <FilterSelect
          label={t('discover.filter.region')}
          any={t('discover.filter.region.any')}
          value={filters.region}
          options={regions.map((value) => ({ value, label: regionName(value, language) }))}
          // Categories differ per country.
          onChange={(region) => setFilters({ region, category: undefined })}
        />
      )}
      <FilterSelect
        label={t('discover.filter.category')}
        any={t('discover.filter.category.any')}
        value={filters.category}
        options={categories}
        onChange={(category) => setFilters({ category })}
      />
      <FilterSelect
        label={t('discover.filter.days')}
        any={t('discover.filter.days.any')}
        value={filters.days}
        options={DAYS.map((days) => ({
          value: String(days),
          label: t('discover.filter.days.last', { count: days }),
        }))}
        onChange={(days) => setFilters({ days: toNumber(days) })}
      />
      <FilterSelect
        label={t('discover.filter.duration')}
        any={t('discover.filter.duration.any')}
        value={filters.min_duration_s}
        options={MINUTES.map((minutes) => ({
          value: String(minutes * 60),
          label: t('discover.filter.duration.min', { minutes }),
        }))}
        onChange={(seconds) => setFilters({ min_duration_s: toNumber(seconds) })}
      />
      <FilterSelect
        label={t('discover.filter.language')}
        any={t('discover.filter.language.any')}
        value={filters.language}
        options={languageOptions(language)}
        onChange={(value) => setFilters({ language: value })}
      />
      <FilterSelect
        label={t('discover.filter.license')}
        any={t('discover.filter.license.any')}
        value={filters.license}
        options={[{ value: 'creativeCommon', label: t('discover.filter.license.cc') }]}
        onChange={(license) => setFilters({ license })}
      />
      {active && (
        <Button
          variant="quiet"
          className="min-h-8"
          onClick={() => {
            onClear()
            // This button disappears with the filters.
            group.current?.querySelector('select')?.focus()
          }}
        >
          {t('discover.filter.clear')}
        </Button>
      )}
    </div>
  )
}
