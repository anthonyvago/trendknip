import { useCallback, useState } from 'react'

import type { VideoWishes } from '../../api/generate'

export type Wishes = Omit<VideoWishes, 'style_id'> & { styleId: string | null }

const START: Wishes = { styleId: null, prompt: '', ratio: '9:16', seconds: 5, quality: 'draft' }

/** Kept while the app is open, so a look at another screen does not cost a long description. */
let kept = START

export function useWishes(): [Wishes, (change: Partial<Wishes>) => void] {
  const [wishes, setWishes] = useState(kept)
  const change = useCallback((next: Partial<Wishes>) => {
    kept = { ...kept, ...next }
    setWishes(kept)
  }, [])
  return [wishes, change]
}
