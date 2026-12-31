import { useFeedSources, type FeedSource, type FeedVideo } from '../../api/discover'
import type { useI18n } from '../../i18n'
import { regionName, type Option } from './places'

type I18n = ReturnType<typeof useI18n>

/** Name of a source. A popular list has no name of its own, only a country and a category. */
export function sourceName(
  source: FeedSource,
  { t, language }: I18n,
  categories: Option[] = [],
): string {
  if (source.label) return source.label
  const { region, category_id } = source.params
  const category = categories.find(({ value }) => value === category_id)?.label
  const parts = [region && regionName(region, language), category].filter(Boolean)
  return parts.length ? `${t('discover.popular')}: ${parts.join(', ')}` : t('discover.popular')
}

/** Channels of the user, also a paused one. */
export const useOwnChannels = () => (useFeedSources().data ?? []).filter(({ own }) => own)

export const useIsOwnVideo = ({ channel_id }: FeedVideo) =>
  useOwnChannels().some(({ params }) => params.channel_id === channel_id)
