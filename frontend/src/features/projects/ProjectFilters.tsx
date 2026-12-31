import { useI18n } from '../../i18n'
import { TextInput } from '../../components/ui'
import { Segmented } from '../discover/Segmented'
import { FILTERS, type ProjectFilter } from './filter'

export function ProjectFilters({
  search,
  onSearch,
  filter,
  onFilter,
  counts,
}: {
  search: string
  onSearch: (search: string) => void
  filter: ProjectFilter
  onFilter: (filter: ProjectFilter) => void
  counts: Record<ProjectFilter, number>
}) {
  const { t } = useI18n()
  return (
    <div className="flex flex-wrap items-center gap-3">
      <TextInput
        type="search"
        aria-label={t('projects.search')}
        placeholder={t('projects.search')}
        className="max-w-64"
        value={search}
        onChange={(event) => onSearch(event.target.value)}
      />
      <Segmented
        label={t('projects.filter')}
        value={filter}
        options={FILTERS.map((value) => ({
          value,
          label: `${t(`projects.filter.${value}`)} (${counts[value]})`,
        }))}
        onChange={onFilter}
      />
    </div>
  )
}
