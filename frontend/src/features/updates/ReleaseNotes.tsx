import { useId } from 'react'

import { Markdown } from '../../components/Markdown'
import { useI18n } from '../../i18n'

/** What is new in a version. A release without a text of its own only repeats its name. */
export function ReleaseNotes({ version, notes }: { version: string; notes: string | null }) {
  const { t } = useI18n()
  const titleId = useId()
  const text = notes?.trim()
  if (!text || text === `TrendKnip ${version}`) return null
  return (
    <section aria-labelledby={titleId} className="grid gap-2">
      <h3 id={titleId} className="font-semibold">
        {t('updates.whatIsNew')}
      </h3>
      {/* Scrolls with the keyboard as well. */}
      <div
        tabIndex={0}
        role="group"
        aria-labelledby={titleId}
        className="max-h-44 overflow-y-auto rounded-tk border border-line bg-bg px-4 py-3 break-words"
      >
        <Markdown source={text} topLevel={4} />
      </div>
    </section>
  )
}
