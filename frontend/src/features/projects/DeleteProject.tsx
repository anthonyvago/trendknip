import { useDeleteSource, type Source } from '../../api/projects'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'

export function DeleteProject({
  source,
  clipCount,
  onClose,
}: {
  source: Source
  clipCount: number
  onClose: () => void
}) {
  const { t } = useI18n()
  const remove = useDeleteSource()
  return (
    <Dialog
      title={t('projects.delete.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('projects.delete.keep')}</Button>
          <Button
            variant="danger"
            disabled={remove.isPending}
            onClick={() => remove.mutate(source.id, { onSuccess: onClose })}
          >
            {t('projects.delete.confirm')}
          </Button>
        </>
      }
    >
      <p className="font-medium break-words">{source.title}</p>
      <p>{t('projects.delete.text', { count: clipCount })}</p>
      <p className="text-muted">{t('projects.delete.exports')}</p>
      <ErrorNote error={remove.error} />
    </Dialog>
  )
}
