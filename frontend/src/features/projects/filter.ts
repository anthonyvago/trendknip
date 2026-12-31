import { isActive, type Job, type Source } from '../../api/projects'

export type ProjectState = 'busy' | 'attention' | 'ready'
export type ProjectFilter = 'all' | ProjectState
export const FILTERS: ProjectFilter[] = ['all', 'busy', 'attention', 'ready']

/** With fewer projects the whole list is quicker to read than a filter. */
export const FILTER_FROM = 8

/** What a project asks from the user, by its latest analysis. */
export function projectState(latest: Job | undefined): ProjectState {
  if (latest && isActive(latest)) return 'busy'
  // Failed, cancelled, or never started.
  return latest?.status === 'done' ? 'ready' : 'attention'
}

const plain = (text: string) =>
  text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()

/** Every word has to be somewhere in the title or the name of the channel. */
export function matches({ title, channel }: Source, search: string): boolean {
  const text = plain(`${title} ${channel ?? ''}`)
  return plain(search)
    .split(/\s+/)
    .every((word) => text.includes(word))
}
