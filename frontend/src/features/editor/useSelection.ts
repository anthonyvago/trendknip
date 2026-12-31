import { useState } from 'react'

import type { Clip } from '../../api/clips'
import * as selection from './selection'

/** The clips that are chosen together. The one that is open is a separate thing. */
export function useSelection(clips: Clip[], current: string, onOpen: (id: string) => void) {
  const [state, setState] = useState(selection.noSelection)
  const order = clips.map(({ id }) => id)

  const extendTo = (id: string) => {
    setState(selection.extend(state, order, current, id))
    onOpen(id)
  }
  return {
    ids: state.ids,
    toggle: (id: string) => setState(selection.toggle(state, id)),
    add: (id: string) => setState(selection.add(state, current, id)),
    extendTo,
    extendBy: (step: number) => {
      const next = order[order.indexOf(current) + step]
      if (next) extendTo(next)
    },
    all: () => setState(selection.all(order)),
    clear: () => setState(selection.noSelection),
  }
}

export type ClipSelection = ReturnType<typeof useSelection>
