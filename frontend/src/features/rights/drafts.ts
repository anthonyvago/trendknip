import { useState } from 'react'

import type { Basis } from '../../api/rights'

export type Choice = Basis | 'none'

interface Draft {
  choice: Choice | null
  note: string
}

// Lives as long as the window: a visit to another screen must not cost the user the text.
const drafts = new Map<string, Draft>()

/** What the user filled in for a video, also after a visit to another screen. */
export function useRightsDraft(videoOrSourceId: string, saved: Draft) {
  const [draft, setDraft] = useState(() => drafts.get(videoOrSourceId) ?? saved)
  return {
    ...draft,
    change: (part: Partial<Draft>) => {
      const next = { ...draft, ...part }
      drafts.set(videoOrSourceId, next)
      setDraft(next)
    },
  }
}
