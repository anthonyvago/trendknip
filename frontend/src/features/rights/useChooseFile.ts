import { pickFile } from '../../api/bridge'
import { attachFile, VIDEO_EXTENSIONS, type Source } from '../../api/projects'
import { useI18n } from '../../i18n'

/** Let the user choose the file of a source. Returns null when they close the dialog. */
export function useChooseFile() {
  const { t } = useI18n()
  return async (source: Source): Promise<Source | null> => {
    const path = await pickFile([{ name: t('projects.files'), extensions: VIDEO_EXTENSIONS }])
    return path ? attachFile(source.id, path) : null
  }
}
