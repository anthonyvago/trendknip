import { pickFiles } from '../../api/bridge'
import { useAddFootage, useFootage, useRemoveFootage } from '../../api/footage'
import { formatBytes, formatDuration } from '../../app/format'
import { Button, ErrorNote } from '../../components/ui'
import { useFocusAfterRemoval } from '../../components/useFocusAfterRemoval'
import { useI18n } from '../../i18n'
import type { PictureSettingsProps } from './pictureSettings'

const VIDEO = ['mp4', 'mov', 'm4v', 'mkv', 'webm']

/** Recordings of the user, such as gameplay. The files stay where they are. */
export function FootageLibrary({ onReady }: PictureSettingsProps) {
  const { t, language } = useI18n()
  const footage = useFootage()
  const add = useAddFootage()
  const remove = useRemoveFootage()
  // A removed row takes its button along.
  const { target, onFocus } = useFocusAfterRemoval<HTMLButtonElement>()
  const files = footage.data ?? []
  const choose = async () => {
    const paths = await pickFiles([{ name: t('footage.files'), extensions: VIDEO }])
    if (paths.length > 0) add.mutate(paths, { onSuccess: onReady })
  }
  return (
    <div className="grid gap-3 border-t border-line pt-3" onFocus={onFocus}>
      <p className="text-xs text-muted">{t('footage.help')}</p>
      {files.length > 0 && (
        <ul className="grid gap-1" aria-label={t('footage.list')}>
          {files.map((file) => (
            <li key={file.id} className="flex items-center gap-3 text-sm">
              <span className="min-w-0 grow">
                <span className="block truncate">{file.filename}</span>
                <span className={file.missing ? 'text-xs text-bad' : 'text-xs text-muted'}>
                  {file.missing
                    ? t('footage.missing')
                    : `${formatDuration(file.duration_s)} · ${formatBytes(file.size_bytes, language)}`}
                </span>
              </span>
              <Button
                variant="quiet"
                disabled={remove.isPending}
                aria-label={t('footage.remove_name', { name: file.filename })}
                onClick={() => remove.mutate(file.id)}
              >
                {t('footage.remove')}
              </Button>
            </li>
          ))}
        </ul>
      )}
      <ErrorNote error={footage.error ?? add.error ?? remove.error} />
      <div>
        <Button ref={target} busy={add.isPending} onClick={() => void choose()}>
          {t('footage.add')}
        </Button>
      </div>
    </div>
  )
}
