import { useEffect, useId, useState } from 'react'

import { useI18n } from '../../i18n'
import { MOST_VOICES, useVoiceSettings } from './settings'

/** "Voices to choose from", remembered for next time. */
export function VoiceCount() {
  const { t } = useI18n()
  const id = useId()
  const { count, setCount } = useVoiceSettings()
  const [draft, setDraft] = useState(count)
  useEffect(() => setDraft(count), [count])
  const store = () => {
    if (draft !== count) setCount(draft)
  }
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <label htmlFor={id}>{t('voices.count')}</label>
      <input
        id={id}
        type="range"
        min={1}
        max={MOST_VOICES}
        value={draft}
        onChange={(event) => setDraft(Number(event.target.value))}
        onPointerUp={store}
        onKeyUp={store}
        onBlur={store}
        className="w-40 accent-accent"
      />
      <output htmlFor={id} className="w-8 font-semibold tabular-nums">
        {draft}
      </output>
    </div>
  )
}
