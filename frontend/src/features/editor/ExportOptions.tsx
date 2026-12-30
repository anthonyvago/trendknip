import { pickFolder } from '../../api/bridge'
import { useSettings, useUpdateSettings, type Settings } from '../../api/settings'
import { Button, Dialog, ErrorNote, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'

/** The choices that matter per export. The rest is on the settings screen. */
export function ExportOptions({ onClose }: { onClose: () => void }) {
  const { t } = useI18n()
  const settings = useSettings()
  const update = useUpdateSettings()
  if (!settings.data) return null
  const { directory, write_srt } = settings.data.export
  const change = (part: Partial<Settings['export']>) => update.mutate({ export: part })

  const chooseFolder = async () => {
    const path = await pickFolder()
    if (path) change({ directory: path })
  }

  return (
    <Dialog
      title={t('editor.export.options')}
      onClose={onClose}
      footer={
        <Button variant="primary" onClick={onClose}>
          {t('editor.close')}
        </Button>
      }
    >
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <p className="font-medium">{t('editor.export.folder')}</p>
          <p className="text-xs break-all text-muted">
            {directory ?? t('editor.export.folder.default')}
          </p>
        </div>
        <Button className="shrink-0" onClick={() => void chooseFolder()}>
          {t('editor.export.folder.choose')}
        </Button>
      </div>
      <Toggle
        label={t('editor.export.srt')}
        help={t('editor.export.srt.help')}
        checked={write_srt}
        onChange={(checked) => change({ write_srt: checked })}
      />
      <p className="text-xs text-muted">{t('editor.export.all')}</p>
      <ErrorNote error={update.error} />
    </Dialog>
  )
}
