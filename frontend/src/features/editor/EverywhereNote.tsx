import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import type { Everywhere } from './everywhere'

/** After a correction: the same word stands in other places too. */
export function EverywhereNote({ found, onAccept }: { found: Everywhere; onAccept: () => void }) {
  const { t } = useI18n()
  const { otherClips, here } = found
  return (
    <>
      {otherClips
        ? t('editor.everywhere.clips', { count: otherClips })
        : t('editor.everywhere.here', { count: here })}{' '}
      <Button className="btn-small" onClick={onAccept}>
        {t('editor.everywhere')}
      </Button>
    </>
  )
}
