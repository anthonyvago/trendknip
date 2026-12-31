import { useEffect, useState } from 'react'

import { isDesktop } from '../../api/bridge'
import { useSettings } from '../../api/settings'
import { useVersion } from '../../api/system'
import { Button, Dialog } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ReleaseNotes } from './ReleaseNotes'
import { isNewer } from './updateFlow'

/** The version that ran the last time. Stays on this computer when the app is replaced. */
const LAST_VERSION = 'trendknip.last-version'

/** Written for the release, and also shown in the older version that offers the update. */
const NOTES = import.meta.glob<string>('../../../../docs/releases/*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
})
const notesFor = (version: string) =>
  NOTES[`../../../../docs/releases/${version}.md`] ?? null

/** Says once that the app was updated, at the first start of the new version. */
export function UpdatedNote() {
  const { t } = useI18n()
  const version = useVersion()
  const isNewUser = useSettings().data?.general.onboarding_done === false
  const [shown, setShown] = useState<string | null>(null)

  useEffect(() => {
    if (!isDesktop || !version) return
    const last = localStorage.getItem(LAST_VERSION)
    localStorage.setItem(LAST_VERSION, version)
    // Version 0.1.0 did not write down its number yet.
    if (last ? isNewer(version, last) : !isNewUser) setShown(version)
  }, [version, isNewUser])

  if (!shown) return null
  const close = () => setShown(null)
  return (
    <Dialog
      title={t('updates.updated', { version: shown })}
      onClose={close}
      footer={
        <Button variant="primary" data-autofocus onClick={close}>
          {t('updates.updated.close')}
        </Button>
      }
    >
      <p>{t('updates.updated.text')}</p>
      <ReleaseNotes version={shown} notes={notesFor(shown)} />
    </Dialog>
  )
}
