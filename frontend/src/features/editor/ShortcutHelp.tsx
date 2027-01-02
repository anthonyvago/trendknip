import { Button, Dialog, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'
import { isMac } from './platform'
import { SHORTCUT_KEYS, type Shortcut } from './shortcuts'

export function ShortcutHelp({
  goOn,
  onGoOn,
  onClose,
}: {
  /** Whether the next new clip opens after a decision. */
  goOn: boolean
  onGoOn: (goOn: boolean) => void
  onClose: () => void
}) {
  const { t } = useI18n()
  const keys = (shortcut: Shortcut) =>
    SHORTCUT_KEYS[shortcut].split(' ').map((key) => {
      if (key === 'Space') return t('editor.key.space')
      return key === 'Ctrl' && isMac ? '⌘' : key
    })

  return (
    <Dialog
      title={t('editor.shortcuts')}
      onClose={onClose}
      footer={<Button onClick={onClose}>{t('editor.close')}</Button>}
    >
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-5 gap-y-2">
        {(Object.keys(SHORTCUT_KEYS) as Shortcut[]).map((shortcut) => (
          <div key={shortcut} className="contents">
            <dt className="flex gap-1">
              {keys(shortcut).map((key) => (
                <kbd
                  key={key}
                  className="min-w-7 rounded-tk border border-line bg-bg px-1.5 py-0.5 text-center font-sans text-xs"
                >
                  {key}
                </kbd>
              ))}
            </dt>
            <dd>{t(`editor.shortcut.${shortcut}`)}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-5 border-t border-line pt-4">
        <Toggle label={t('editor.go_on')} checked={goOn} onChange={onGoOn} />
      </div>
    </Dialog>
  )
}
