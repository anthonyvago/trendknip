import { useState } from 'react'

import { openExternal } from '../../api/bridge'
import { useSettings, type Settings } from '../../api/settings'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'

/** The calendar of Postiz. It has no address for the editor of one post. */
export function postizCalendar({ postiz_mode: mode, postiz_url: address }: Settings['publish']) {
  if (mode === 'cloud') return 'https://platform.postiz.com/launches'
  try {
    return `${new URL(address).origin}/launches`
  } catch {
    return null
  }
}

/** Opens a page in the browser. If that fails, the user can still copy the address. */
export function ExternalLink({ url, label }: { url: string; label: string }) {
  const { t } = useI18n()
  const [failed, setFailed] = useState(false)
  return (
    <>
      <Button onClick={() => void openExternal(url).catch(() => setFailed(true))}>{label}</Button>
      {failed && (
        <p role="alert" className="basis-full text-xs break-all select-text">
          {t('publish.post.open.failed', { url })}
        </p>
      )}
    </>
  )
}

export function OpenPostiz() {
  const { t } = useI18n()
  const publish = useSettings().data?.publish
  const url = publish && postizCalendar(publish)
  return url ? <ExternalLink url={url} label={t('publish.post.open_postiz')} /> : null
}
