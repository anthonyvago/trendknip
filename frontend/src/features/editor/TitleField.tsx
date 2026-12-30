import { useState } from 'react'

import { useI18n } from '../../i18n'

/** An empty title is never kept: leaving the field brings the earlier one back. */
export function TitleField({
  title,
  onTitle,
}: {
  title: string
  /** `continuous` while typing, so that is one step to undo. */
  onTitle: (title: string, continuous: boolean) => void
}) {
  const { t } = useI18n()
  const [before, setBefore] = useState(title)
  const [empty, setEmpty] = useState(false)

  return (
    <input
      className="w-full rounded-tk border border-transparent bg-transparent px-2 py-1 text-center font-display font-semibold text-ellipsis hover:border-line focus:border-line"
      aria-label={t('editor.title')}
      placeholder={before}
      value={empty ? '' : title}
      onFocus={() => setBefore(title)}
      onChange={({ target }) => {
        const isEmpty = target.value.trim() === ''
        setEmpty(isEmpty)
        if (!isEmpty) onTitle(target.value, true)
      }}
      onBlur={() => {
        if (empty) onTitle(before, false)
        setEmpty(false)
      }}
      onKeyDown={(event) => event.key === 'Enter' && event.currentTarget.blur()}
    />
  )
}
