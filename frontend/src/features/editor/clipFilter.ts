/** Which clips a long list shows. */
import type { Clip, ClipStatus } from '../../api/clips'

/** With fewer clips the list is easy to look through. */
export const LONG_LIST = 10

export const FILTERS = ['all', 'candidate', 'kept', 'exported'] as const
export type ClipFilter = (typeof FILTERS)[number]

const isShown = (status: ClipStatus, filter: ClipFilter) => filter === 'all' || status === filter

export const filtered = (clips: Clip[], filter: ClipFilter) =>
  filter === 'all' ? clips : clips.filter(({ status }) => isShown(status, filter))

/** The clip one step up or down in the list. The open one may be hidden by the filter. */
export function neighbourOf(
  all: readonly Clip[],
  shown: readonly Clip[],
  current: string,
  step: 1 | -1,
): string | undefined {
  const order = all.map(({ id }) => id)
  const at = order.indexOf(current)
  const rest = shown.filter(({ id }) => (order.indexOf(id) - at) * step > 0)
  return (step > 0 ? rest[0] : rest.at(-1))?.id
}
