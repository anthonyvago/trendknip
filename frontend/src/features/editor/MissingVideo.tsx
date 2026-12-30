import { useMutation } from '@tanstack/react-query'

import { useRefreshProjects, type Source } from '../../api/projects'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useChooseFile } from '../rights/useChooseFile'

/** In place of the player, after the video file was cleaned up. */
export function MissingVideo({ source }: { source: Source }) {
  const { t } = useI18n()
  const chooseFile = useChooseFile()
  const refresh = useRefreshProjects()
  const choose = useMutation({
    mutationFn: async () => {
      if (await chooseFile(source)) await refresh()
    },
  })
  return (
    <section
      aria-label={t('editor.missing.title')}
      className="grid h-full content-center justify-items-center gap-3 rounded-tk border border-dashed border-line px-5 text-center"
    >
      <h2 className="font-display font-semibold">{t('editor.missing.title')}</h2>
      <p className="max-w-sm text-sm text-muted">{t('editor.missing.text')}</p>
      <ErrorNote error={choose.error} />
      <Button variant="primary" disabled={choose.isPending} onClick={() => choose.mutate()}>
        {t('rights.file.choose')}
      </Button>
    </section>
  )
}
