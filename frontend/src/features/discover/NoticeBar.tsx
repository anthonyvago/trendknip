import { useEffect } from 'react'

import { Button, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import type { Notice } from './useVideoActions'

const VISIBLE_MS = 6_000

/** Short confirmation at the bottom of the window. Errors stay until the user closes them. */
export function NoticeBar({ notice, onClose }: { notice: Notice | null; onClose: () => void }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const isError = notice?.error !== undefined

  useEffect(() => {
    if (!notice || isError) return
    const timer = window.setTimeout(onClose, VISIBLE_MS)
    return () => window.clearTimeout(timer)
  }, [notice, isError, onClose])

  return (
    <div role="status" className="pointer-events-none fixed inset-x-0 bottom-5 z-30 px-4 min-[44rem]:pl-52">
      {notice && (
        <div
          className={`pointer-events-auto mx-auto flex w-fit max-w-xl items-center gap-3 rounded-tk border bg-surface py-2 pr-2 pl-4 text-sm shadow-lg ${isError ? 'border-bad' : 'border-line'}`}
        >
          <p>{isError ? errorText(notice.error) : notice.text}</p>
          <Button variant="quiet" onClick={onClose}>
            {t('discover.close')}
          </Button>
        </div>
      )}
    </div>
  )
}
