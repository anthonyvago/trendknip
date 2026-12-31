/** What happens after a clip is approved or rejected. */
import { useState } from 'react'

import type { Clip } from '../../api/clips'

/** The first clip after this one that nobody has judged yet, and then from the top again. */
export function nextNew(clips: readonly Clip[], current: string): string | null {
  const at = clips.findIndex(({ id }) => id === current)
  const order = [...clips.slice(at + 1), ...clips.slice(0, Math.max(0, at))]
  return order.find(({ status }) => status === 'candidate')?.id ?? null
}

const KEY = 'trendknip.editor.go_on'

/** Whether the next new clip opens by itself. On, unless the user turned it off. */
export function useGoOn() {
  const [goOn, setGoOn] = useState(() => localStorage.getItem(KEY) !== '0')
  return {
    goOn,
    setGoOn: (value: boolean) => {
      localStorage.setItem(KEY, value ? '1' : '0')
      setGoOn(value)
    },
  }
}
