import { useEffect, useRef } from 'react'

import { useVersion } from '../../api/system'
import { formatBytes } from '../../app/format'
import { Button, Dialog, ProgressBar } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { ReleaseNotes } from './ReleaseNotes'
import { Announcement } from './UpdateBar'
import { offered, progressOf, type Phase } from './updateFlow'
import { useAppUpdates } from './UpdatesProvider'

/** Downloading and installing, from the button in the corner (SPECIFICATION.md, chapter 11). */
export function UpdateDialog() {
  const { t } = useI18n()
  const { phase, close } = useAppUpdates()
  const version = useVersion()
  const update = offered(phase)
  const content = useRef<HTMLDivElement>(null)

  // Buttons disappear when a step ends. The window itself takes the focus and not the next
  // button, or someone who presses Enter at that moment installs by accident.
  useEffect(() => {
    if (document.activeElement === document.body) content.current?.closest('dialog')?.focus()
  })

  if (!update) return null
  return (
    <Dialog
      title={t('updates.title')}
      // Once installing has begun, the app closes at any moment.
      onClose={() => phase.name !== 'installing' && close()}
      // The key makes new buttons for each step. React would otherwise turn a focused
      // "Close" into "Install update".
      footer={<Buttons key={stepOf(phase)} />}
    >
      <div ref={content} className="grid min-w-0 gap-4">
        <p>{t('updates.versions', { current: version ?? '…', next: update.version })}</p>
        <Step phase={phase} />
        <ReleaseNotes version={update.version} notes={update.notes} />
        <Announcement />
      </div>
    </Dialog>
  )
}

const stepOf = (phase: Phase) =>
  phase.name === 'downloaded' && phase.hold
    ? `${phase.hold.reason} ${phase.hold.reason === 'working' && phase.hold.waiting}`
    : phase.name

function Step({ phase }: { phase: Phase }) {
  const { t, language } = useI18n()
  switch (phase.name) {
    case 'downloading': {
      const progress = progressOf(phase)
      const size = (bytes: number) => formatBytes(bytes, language)
      return (
        <div className="grid gap-2">
          <ProgressBar value={progress} label={t('updates.downloading')} />
          <p className="flex justify-between gap-4 text-muted tabular-nums">
            <span>
              {progress === null
                ? t('updates.downloading')
                : t('updates.button.downloading', { percent: Math.floor(progress * 100) })}
            </span>
            {phase.total && (
              <span>
                {t('updates.size', { received: size(phase.received), total: size(phase.total) })}
              </span>
            )}
          </p>
          <p className="text-muted">{t('updates.downloading.help')}</p>
        </div>
      )
    }
    case 'downloaded':
      if (phase.hold?.reason === 'unknown') {
        return <p role="alert">{t('updates.unknownWork')}</p>
      }
      if (phase.hold) return <Working {...phase.hold} />
      return (
        <div className="grid gap-1">
          <p className="font-semibold">{t('updates.ready', { version: phase.update.version })}</p>
          <p className="text-muted">{t('updates.ready.help')}</p>
        </div>
      )
    case 'installing':
      return <p role="status">{t('updates.installing')}</p>
    case 'error': {
      const key = `updates.error.${phase.code}`
      const fallback = `updates.error.${phase.during}_failed`
      return (
        <p role="alert" className="rounded-tk border border-bad px-4 py-3">
          {t(hasMessage(key) ? key : hasMessage(fallback) ? fallback : 'updates.error.unknown')}
        </p>
      )
    }
    default:
      return null
  }
}

function Working({ work, waiting }: { work: string[]; waiting: boolean }) {
  const { t } = useI18n()
  return (
    <div role="status" className="grid gap-2">
      <p className="font-semibold">{t(waiting ? 'updates.waiting' : 'updates.busy')}</p>
      <ul className="list-disc pl-5">
        {work.map((kind) => {
          const key = `updates.work.${kind}`
          return <li key={kind}>{t(hasMessage(key) ? key : 'updates.work.other')}</li>
        })}
      </ul>
      <p className="text-muted">{t(waiting ? 'updates.waiting.help' : 'updates.busy.help')}</p>
    </div>
  )
}

function Buttons() {
  const { t } = useI18n()
  const { phase, download, cancel, install, wait, retry, close } = useAppUpdates()
  switch (phase.name) {
    case 'downloading':
      return (
        <>
          <Button
            onClick={() => {
              cancel()
              close()
            }}
          >
            {t('updates.cancel')}
          </Button>
          <Button data-autofocus onClick={close}>
            {t('updates.close')}
          </Button>
        </>
      )
    case 'downloaded':
      if (phase.hold?.reason === 'working') {
        return phase.hold.waiting ? (
          <>
            <Button onClick={() => wait(false)}>{t('updates.doNotWait')}</Button>
            <Button onClick={close}>{t('updates.close')}</Button>
          </>
        ) : (
          <>
            <Button onClick={close}>{t('updates.later')}</Button>
            <Button variant="primary" onClick={() => wait(true)}>
              {t('updates.wait')}
            </Button>
          </>
        )
      }
      return (
        <>
          <Button data-autofocus onClick={close}>
            {t('updates.later')}
          </Button>
          <Button variant="primary" onClick={() => void install()}>
            {t(phase.hold ? 'updates.retry' : 'updates.install')}
          </Button>
        </>
      )
    case 'available':
      return (
        <>
          <Button data-autofocus onClick={close}>
            {t('updates.later')}
          </Button>
          <Button variant="primary" onClick={() => void download(phase.update)}>
            {t('updates.download')}
          </Button>
        </>
      )
    case 'error':
      return (
        <>
          <Button data-autofocus onClick={close}>
            {t('updates.close')}
          </Button>
          <Button variant="primary" onClick={() => void retry()}>
            {t('updates.retry')}
          </Button>
        </>
      )
    default:
      return null
  }
}
