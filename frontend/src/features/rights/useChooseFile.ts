import { pickFile } from '../../api/bridge'
import { attachFile, VIDEO_EXTENSIONS, type Source } from '../../api/projects'
import { useI18n } from '../../i18n'

/** Let the user choose the file of a source. Returns null when they close the dialog. */
export function useChooseFile() {
  const { t } = useI18n()
  /** `onPicked` runs once there is a file, and before the app takes it over. */
  return async (source: Source, onPicked?: () => Promise<unknown>): Promise<Source | null> => {
    const path = await pickFile([{ name: t('projects.files'), extensions: VIDEO_EXTENSIONS }])
    if (!path) return null
    await onPicked?.()
    return attachFile(source.id, path)
  }
}
