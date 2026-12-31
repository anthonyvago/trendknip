/** Which clips are chosen together in the list, as pure functions. */

export interface Selection {
  ids: ReadonlySet<string>
  /** Where a range starts that Shift extends. */
  anchor: string | null
}

export const noSelection: Selection = { ids: new Set(), anchor: null }

export const toggle = ({ ids }: Selection, id: string): Selection => {
  const next = new Set(ids)
  if (!next.delete(id)) next.add(id)
  return { ids: next, anchor: id }
}

/** Ctrl and click. As in a file manager, the clip that is open takes part. */
export const add = (selection: Selection, current: string, id: string): Selection =>
  selection.ids.size === 0 && id !== current
    ? { ids: new Set([current, id]), anchor: id }
    : toggle(selection, id)

/** Everything between the start of the range and this clip, in either direction. */
export function extend(
  { anchor }: Selection,
  order: readonly string[],
  current: string,
  id: string,
): Selection {
  const start = anchor !== null && order.includes(anchor) ? anchor : current
  const [from, to] = [order.indexOf(start), order.indexOf(id)].sort((a, b) => a - b) as [
    number,
    number,
  ]
  return { ids: new Set(order.slice(from, to + 1)), anchor: start }
}

export const all = (order: readonly string[]): Selection => ({
  ids: new Set(order),
  anchor: order[0] ?? null,
})
